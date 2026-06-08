"""The verification-first agent loop, modelled as a LangGraph state machine.

Nodes:  analyze -> spec -> generate -> run -> (diagnose -> repair -> run)* -> done

Each node emits StreamEvents through an asyncio.Queue so the FastAPI layer can
stream live progress (SSE) while the graph runs in a background task.
"""
from __future__ import annotations

import asyncio
import re
from typing import Any, Optional, TypedDict

from langgraph.graph import END, StateGraph

from .config import settings
from .llm import extract_code, llm, sanitize_tests
from .models import Iteration, MigrationRequest, Mode, StreamEvent, TestResult
from .prompts import (
    ANALYZE_SYSTEM,
    ANALYZE_USER,
    AUDIT_SYSTEM,
    AUDIT_USER,
    PORT_SYSTEM,
    PORT_USER,
    REPAIR_SYSTEM,
    REPAIR_TESTS_SYSTEM,
    REPAIR_TESTS_USER,
    REPAIR_USER,
    REWRITE_SYSTEM,
    REWRITE_USER,
    SPEC_SYSTEM,
    SPEC_USER,
    is_migrate,
    render,
)

# Signals that a failure lives in the test code (the oracle) rather than the module.
_TEST_DEFECT = re.compile(
    r"(NameError|SyntaxError|IndentationError|ImportError|ModuleNotFoundError"
    r"|errors during collection|INTERNALERROR)",
)


def _is_oracle_defect(output: str) -> bool:
    """True when the failure is a defect in the test file itself (so we repair the oracle).

    We only treat it as an oracle defect when the offending traceback points at the test
    file, not at target.py — an ImportError raised *by* target.py is a code bug.
    """
    if not _TEST_DEFECT.search(output):
        return False
    # If the deepest traceback frame is target.py itself, it's a code bug, not a test bug.
    frames = re.findall(r"^([\w./\\]+\.py):\d+", output, re.M)
    if frames:
        last = frames[-1].replace("\\", "/").split("/")[-1]
        if last == "target.py":
            return False
    return "test_target.py" in output or not frames
from .sandbox import get_sandbox


class GraphState(TypedDict, total=False):
    req: MigrationRequest
    analysis: str
    tests: str
    code: str
    last_result: Optional[TestResult]
    iteration: int
    iterations: list[Iteration]
    emit: Any  # callable(StreamEvent) -> awaitable
    done: bool
    success: bool


async def _emit(state: GraphState, ev: StreamEvent) -> None:
    await state["emit"](ev)


# ---- nodes --------------------------------------------------------------------

async def analyze_node(state: GraphState) -> GraphState:
    req = state["req"]
    await _emit(state, StreamEvent(type="status", phase="analyze",
                                   message="Analysing source behaviour"))
    analysis = await llm.chat(
        ANALYZE_SYSTEM,
        render(ANALYZE_USER, source_language=req.source_language,
               filename=req.filename, source_code=req.source_code),
    )
    state["analysis"] = analysis.strip()
    await _emit(state, StreamEvent(type="analysis", phase="analyze",
                                   data={"analysis": state["analysis"]}))
    return state


async def spec_node(state: GraphState) -> GraphState:
    await _emit(state, StreamEvent(type="status", phase="spec",
                                   message="Generating pytest oracle"))
    req = state["req"]
    raw = await llm.chat(
        SPEC_SYSTEM,
        render(SPEC_USER, analysis=state["analysis"],
               source_language=req.source_language, source_code=req.source_code),
    )
    state["tests"] = sanitize_tests(extract_code(raw))
    await _emit(state, StreamEvent(type="tests", phase="spec",
                                   data={"tests": state["tests"]}))

    # Audit the oracle against the source (verify the verifier) — only meaningful for
    # migrate, where the source is ground truth and cannot be executed directly.
    if is_migrate(req.mode):
        await _emit(state, StreamEvent(type="status", phase="spec",
                                       message="Auditing oracle against source"))
        audited = await llm.chat(
            AUDIT_SYSTEM,
            render(AUDIT_USER, source_language=req.source_language,
                   source_code=req.source_code, tests=state["tests"]),
        )
        state["tests"] = sanitize_tests(extract_code(audited))
        await _emit(state, StreamEvent(type="tests", phase="spec",
                                       data={"tests": state["tests"]}))
    return state


async def generate_node(state: GraphState) -> GraphState:
    req = state["req"]
    migrate = is_migrate(req.mode)
    phase = "port" if migrate else "rewrite"
    label = "Porting to Python" if migrate else "Refactoring in place"
    await _emit(state, StreamEvent(type="status", phase=phase, message=label))

    if migrate:
        system = render(PORT_SYSTEM, target_language=req.target_language)
        user = render(PORT_USER, source_language=req.source_language,
                      target_language=req.target_language,
                      analysis=state["analysis"], source_code=req.source_code,
                      instructions=req.instructions)
    else:
        system = REWRITE_SYSTEM
        user = render(REWRITE_USER, source_language=req.source_language,
                      analysis=state["analysis"], source_code=req.source_code,
                      instructions=req.instructions)

    raw = await llm.chat(system, user)
    state["code"] = extract_code(raw)
    state["iteration"] = 0
    state["iterations"] = []
    await _emit(state, StreamEvent(type="code", phase=phase,
                                   data={"code": state["code"]}))
    return state


async def run_node(state: GraphState) -> GraphState:
    n = state.get("iteration", 0)
    await _emit(state, StreamEvent(type="status", phase="run", iteration=n,
                                   message=f"Running pytest (iteration {n + 1})"))
    sandbox = get_sandbox()
    result = await sandbox.run_tests(state["code"], state["tests"])
    state["last_result"] = result
    await _emit(state, StreamEvent(type="run", phase="run", iteration=n,
                                   data=result.model_dump()))

    state.setdefault("iterations", []).append(
        Iteration(n=n, code=state["code"], test_result=result)
    )
    return state


async def diagnose_node(state: GraphState) -> GraphState:
    """Repair: route to oracle-repair (test defect) or code-repair (logic failure)."""
    req = state["req"]
    n = state.get("iteration", 0)
    result = state["last_result"]
    target = req.target_language if is_migrate(req.mode) else req.source_language
    test_output = (result.stdout + "\n" + result.stderr).strip()[-6000:]

    if _is_oracle_defect(test_output):
        # The bug is in the generated test file — fix the oracle, leave the code alone.
        await _emit(state, StreamEvent(
            type="status", phase="repair", iteration=n,
            message="Oracle defect detected — repairing the test-suite"))
        raw = await llm.chat(
            REPAIR_TESTS_SYSTEM,
            render(REPAIR_TESTS_USER, source_language=req.source_language,
                   source_code=req.source_code, code=state["code"],
                   tests=state["tests"], test_output=test_output),
        )
        state["tests"] = sanitize_tests(extract_code(raw))
        diagnosis = "Repaired the pytest oracle (test-side defect)."
        if state["iterations"]:
            state["iterations"][-1].diagnosis = diagnosis
        await _emit(state, StreamEvent(type="diagnosis", phase="repair", iteration=n,
                                       data={"diagnosis": diagnosis}))
        await _emit(state, StreamEvent(type="tests", phase="repair",
                                       data={"tests": state["tests"]}))
        state["iteration"] = n + 1
        return state

    # Otherwise the module under test is wrong — repair the code.
    await _emit(state, StreamEvent(type="status", phase="repair", iteration=n,
                                   message=f"Diagnosing {result.failed} failed / "
                                           f"{result.errors} errored — repairing code"))
    raw = await llm.chat(
        REPAIR_SYSTEM,
        render(REPAIR_USER, target_language=target, code=state["code"],
               tests=state["tests"], test_output=test_output),
    )
    diagnosis = raw.split("```")[0].strip()[:1200]
    state["code"] = extract_code(raw)
    state["iteration"] = n + 1
    if state["iterations"]:
        state["iterations"][-1].diagnosis = diagnosis
    await _emit(state, StreamEvent(type="diagnosis", phase="repair", iteration=n,
                                   data={"diagnosis": diagnosis}))
    await _emit(state, StreamEvent(type="code", phase="repair", iteration=n + 1,
                                   data={"code": state["code"]}))
    return state


async def done_node(state: GraphState) -> GraphState:
    result = state.get("last_result")
    success = bool(result and result.success)
    state["success"] = success
    state["done"] = True
    await _emit(state, StreamEvent(
        type="done", phase="done",
        message="All tests passed" if success else "Stopped before all tests passed",
        data={"success": success,
              "iterations": len(state.get("iterations", [])),
              "result": result.model_dump() if result else None},
    ))
    return state


# ---- edges --------------------------------------------------------------------

def after_run(state: GraphState) -> str:
    result = state["last_result"]
    if result.success:
        return "finish"
    if state.get("iteration", 0) >= settings.max_repair_iterations - 1:
        return "finish"  # budget exhausted
    return "repair"


def build_graph():
    g = StateGraph(GraphState)
    g.add_node("analyze", analyze_node)
    g.add_node("spec", spec_node)
    g.add_node("generate", generate_node)
    g.add_node("run", run_node)
    g.add_node("repair", diagnose_node)
    g.add_node("finish", done_node)

    g.set_entry_point("analyze")
    g.add_edge("analyze", "spec")
    g.add_edge("spec", "generate")
    g.add_edge("generate", "run")
    g.add_conditional_edges("run", after_run, {"repair": "repair", "finish": "finish"})
    g.add_edge("repair", "run")
    g.add_edge("finish", END)
    return g.compile()


GRAPH = build_graph()


async def run_migration(req: MigrationRequest):
    """Run the loop, yielding StreamEvents as they happen."""
    queue: asyncio.Queue = asyncio.Queue()

    async def emit(ev: StreamEvent):
        await queue.put(ev)

    state: GraphState = {"req": req, "emit": emit}

    async def driver():
        try:
            await GRAPH.ainvoke(
                state, config={"recursion_limit": settings.max_repair_iterations * 4 + 20}
            )
        except Exception as exc:  # surface fatal errors to the stream
            await queue.put(StreamEvent(type="error", message=str(exc)))
        finally:
            await queue.put(None)  # sentinel

    task = asyncio.create_task(driver())
    try:
        while True:
            ev = await queue.get()
            if ev is None:
                break
            yield ev
    finally:
        if not task.done():
            task.cancel()
