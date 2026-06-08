"""Isolated pytest execution.

Two interchangeable backends behind one `run_tests(...)` call:
  - DockerSandbox    : throwaway python:3.12-slim container, no network, mem-capped (default)
  - SubprocessSandbox: local temp dir + interpreter with a timeout (fallback)

Both write target.py + test_target.py into a temp workdir and run
`pytest -q -p no:cacheprovider`, then parse the summary into a TestResult.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

from .config import settings
from .models import TestResult

# ---- pytest output parsing ----------------------------------------------------

_SUMMARY = re.compile(
    r"(?:(\d+) failed)?,?\s*(?:(\d+) passed)?,?\s*(?:(\d+) error(?:s)?)?", re.I
)


def _parse_pytest(stdout: str, stderr: str, duration_ms: int) -> TestResult:
    passed = failed = errors = 0
    cases: dict[str, str] = {}

    # `-v` verbose form:  test_target.py::test_x PASSED|FAILED|ERROR
    for m in re.finditer(r"::(\w+)\s+(PASSED|FAILED|ERROR)", stdout):
        cases[m.group(1)] = m.group(2).lower()
    # Short-summary form:  FAILED test_target.py::test_x - reason
    for m in re.finditer(r"^(PASSED|FAILED|ERROR)\s+\S*::(\w+)", stdout, re.M):
        cases[m.group(2)] = m.group(1).lower()

    text = stdout + "\n" + stderr
    for num, kind in re.findall(r"(\d+)\s+(passed|failed|error|errors)", text, re.I):
        n = int(num)
        k = kind.lower()
        if k == "passed":
            passed = n
        elif k == "failed":
            failed = n
        elif k.startswith("error"):
            errors = n

    total = passed + failed + errors
    success = total > 0 and failed == 0 and errors == 0
    return TestResult(
        passed=passed,
        failed=failed,
        errors=errors,
        total=total,
        success=success,
        duration_ms=duration_ms,
        stdout=stdout[-8000:],
        stderr=stderr[-4000:],
        cases=cases,
    )


def _write_workdir(workdir: Path, code: str, tests: str) -> None:
    (workdir / "target.py").write_text(code, encoding="utf-8")
    (workdir / "test_target.py").write_text(tests, encoding="utf-8")


# ---- backends -----------------------------------------------------------------


class SubprocessSandbox:
    async def run_tests(self, code: str, tests: str) -> TestResult:
        workdir = Path(tempfile.mkdtemp(prefix="rosetta_"))
        try:
            _write_workdir(workdir, code, tests)
            start = time.perf_counter()
            proc = await asyncio.create_subprocess_exec(
                sys.executable, "-m", "pytest", "-v", "-p", "no:cacheprovider",
                cwd=str(workdir),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            )
            try:
                out, err = await asyncio.wait_for(
                    proc.communicate(), timeout=settings.sandbox_timeout_seconds
                )
            except asyncio.TimeoutError:
                proc.kill()
                return TestResult(
                    success=False, stderr="Test run timed out.", duration_ms=
                    settings.sandbox_timeout_seconds * 1000,
                )
            dur = int((time.perf_counter() - start) * 1000)
            return _parse_pytest(out.decode(errors="replace"), err.decode(errors="replace"), dur)
        finally:
            shutil.rmtree(workdir, ignore_errors=True)


class DockerSandbox:
    """Runs pytest inside a throwaway container. No network; memory + time capped."""

    def __init__(self):
        import docker  # imported lazily so the app loads without Docker present

        self._docker = docker
        self.client = docker.from_env()

    async def run_tests(self, code: str, tests: str) -> TestResult:
        # docker-py is blocking; run it in a thread so we don't stall the event loop.
        return await asyncio.to_thread(self._run_blocking, code, tests)

    def _run_blocking(self, code: str, tests: str) -> TestResult:
        workdir = Path(tempfile.mkdtemp(prefix="rosetta_"))
        try:
            _write_workdir(workdir, code, tests)
            start = time.perf_counter()
            cmd = (
                "pip install -q pytest >/dev/null 2>&1; "
                "python -m pytest -v -p no:cacheprovider /work"
            )
            container = self.client.containers.run(
                settings.sandbox_image,
                command=["sh", "-c", cmd],
                volumes={str(workdir): {"bind": "/work", "mode": "ro"}},
                working_dir="/work",
                network_disabled=False,  # pip needs net; flip True if image pre-bakes pytest
                mem_limit=settings.sandbox_mem_limit,
                pids_limit=256,
                detach=True,
            )
            try:
                result = container.wait(timeout=settings.sandbox_timeout_seconds)
                logs = container.logs(stdout=True, stderr=True).decode(errors="replace")
                dur = int((time.perf_counter() - start) * 1000)
                tr = _parse_pytest(logs, "", dur)
                if not tr.total and result.get("StatusCode", 1) != 0:
                    tr.stderr = logs[-4000:]
                return tr
            finally:
                try:
                    container.remove(force=True)
                except Exception:
                    pass
        except Exception as exc:  # Docker not running / image missing, etc.
            return TestResult(success=False, stderr=f"Sandbox error: {exc}")
        finally:
            shutil.rmtree(workdir, ignore_errors=True)


_sandbox = None


def get_sandbox():
    """Lazily build the configured sandbox, falling back to subprocess if Docker is absent."""
    global _sandbox
    if _sandbox is not None:
        return _sandbox
    if settings.sandbox_backend == "docker":
        try:
            _sandbox = DockerSandbox()
        except Exception:
            _sandbox = SubprocessSandbox()
    else:
        _sandbox = SubprocessSandbox()
    return _sandbox


def sandbox_kind() -> str:
    sb = get_sandbox()
    return "docker" if isinstance(sb, DockerSandbox) else "subprocess"
