"""Pydantic schemas shared across the API and the agent graph."""
from __future__ import annotations

from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, Field


class Mode(str, Enum):
    MIGRATE = "migrate"   # source language -> Python
    REFACTOR = "refactor"  # same language, behaviour-preserving cleanup


class MigrationRequest(BaseModel):
    mode: Mode = Mode.MIGRATE
    source_language: str = "python"      # informational; the model reads the code
    target_language: str = "python"      # v1 runnable target
    filename: str = "module"
    source_code: str = Field(..., min_length=1)
    instructions: str = ""               # optional user steering


class TestResult(BaseModel):
    passed: int = 0
    failed: int = 0
    errors: int = 0
    total: int = 0
    success: bool = False
    duration_ms: int = 0
    stdout: str = ""
    stderr: str = ""
    # parsed per-test outcomes: name -> "passed"|"failed"|"error"
    cases: dict[str, str] = Field(default_factory=dict)


class Iteration(BaseModel):
    n: int
    code: str
    test_result: Optional[TestResult] = None
    diagnosis: str = ""
    repair_note: str = ""


# ---- Streaming event envelope -------------------------------------------------

EventType = Literal[
    "status",       # high-level phase change
    "log",          # narration line
    "analysis",     # behaviour spec
    "tests",        # generated test code
    "code",         # current ported/refactored code
    "run",          # a TestResult
    "diagnosis",    # failure analysis
    "iteration",    # an Iteration summary
    "done",         # terminal success/failure
    "error",        # fatal error
]


class StreamEvent(BaseModel):
    type: EventType
    phase: str = ""
    message: str = ""
    iteration: int = 0
    data: dict = Field(default_factory=dict)

    def sse(self) -> dict:
        """Shape consumed by sse_starlette EventSourceResponse."""
        return {"event": self.type, "data": self.model_dump_json()}
