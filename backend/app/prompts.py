"""Prompt templates for each node of the verification-first loop."""
from __future__ import annotations

from .models import Mode

# ---- 1. ANALYZE ---------------------------------------------------------------

ANALYZE_SYSTEM = """You are a senior software engineer performing behavioural analysis.
You read a source module and describe WHAT it does — its public API, the contract of
each function/class, edge cases, and externally observable behaviour. You never describe
HOW it is implemented internally. Be precise and exhaustive about inputs, outputs,
error conditions and side effects, because tests will be written from your description."""

ANALYZE_USER = """Source language: {source_language}
Filename: {filename}

Analyse the following module and produce a concise behaviour specification.

```{source_language}
{source_code}
```

Return a markdown spec with:
- **Public surface**: every function/class a caller would use, with signatures.
- **Behaviour**: for each, the input→output contract in plain language.
- **Edge cases & errors**: boundary conditions and how errors are signalled.
- **Side effects**: I/O, mutation, global state (or "none").
"""

# ---- 2. SPEC (generate tests) -------------------------------------------------

SPEC_SYSTEM = """You are a meticulous test engineer who writes pytest suites that act as an
executable specification (an oracle). The tests you write are the contract the
implementation must satisfy, so correctness of the TESTS themselves is critical — a wrong
assertion poisons the whole loop.

Hard rules:
- Start the file with `import pytest` and `import target`.
- Reference ONLY public names that appear VERBATIM in the source. Do not invent
  snake_case aliases or rename anything (if the source exports `parseAmount`, call
  `target.parseAmount`, never `target.parse_amount`).
- This is a PYTHON test file. Use Python built-in exceptions only. For any case where the
  source throws/raises an error, assert `with pytest.raises(Exception):` — NEVER reference
  JavaScript names like `Error`, and do not import undefined names.
- Derive every expected value by carefully tracing the ACTUAL source logic step by step,
  using Python semantics (note integer floor division rounds toward negative infinity).
  If unsure of an exact output, omit that assertion rather than guess.
- Deterministic only: no network, filesystem, randomness, or sleeping.
Output ONLY a single pytest file in one ```python code block."""

SPEC_USER = """Behaviour specification:
{analysis}

Authoritative source ({source_language}) — trace this exactly to compute expected values:
```{source_language}
{source_code}
```

The implementation under test is importable as `target` (target.py sits next to the tests).

Write a pytest file (6-15 focused tests) covering the happy path, edge cases and error
conditions. Use the EXACT public names from the source. Begin with `import pytest` and
`import target`. Output ONLY the pytest file in one ```python block."""

# ---- 2b. AUDIT (verify the oracle against the source) -------------------------

AUDIT_SYSTEM = """You audit a pytest oracle against the authoritative source module. The
source is GROUND TRUTH. For every assertion, mentally execute the SOURCE step by step and
confirm the expected value is EXACTLY what the source produces — pay special attention to
off-by-one slicing (e.g. slice(0, max-3)), boundary conditions (<= vs <), early returns,
and integer/floor semantics. Correct any assertion whose expected value does not match the
source. Do not remove tests or reduce coverage. Keep `import pytest` and `import target`.
Output ONLY the corrected pytest file in one ```python block."""

AUDIT_USER = """Authoritative source ({source_language}) — GROUND TRUTH:
```{source_language}
{source_code}
```

pytest oracle to audit (fix only wrong expected values; keep structure & coverage):
```python
{tests}
```

Trace the source for each assertion and output ONLY the corrected pytest file."""


# ---- 3a. PORT (migrate) -------------------------------------------------------

PORT_SYSTEM = """You are an expert polyglot engineer who ports code between languages while
preserving exact observable behaviour. You write idiomatic, clean {target_language}.
The port must expose the same public surface (same names, same call semantics) so that a
behavioural test-suite passes unchanged. Output ONLY the {target_language} module in one
code block — no commentary."""

PORT_USER = """Port this {source_language} module to {target_language}.
Keep the public function/class names IDENTICAL so existing tests resolve them.

Behaviour spec (authoritative):
{analysis}

Source ({source_language}):
```{source_language}
{source_code}
```
{instructions}
Output ONLY the {target_language} module."""

# ---- 3b. REWRITE (refactor) ---------------------------------------------------

REWRITE_SYSTEM = """You are a staff engineer performing a behaviour-preserving refactor.
You improve readability, structure, naming and idioms WITHOUT changing any observable
behaviour or the public API. Every existing test must still pass. Output ONLY the
refactored module in one code block — no commentary."""

REWRITE_USER = """Refactor this {source_language} module. Preserve the public API and all
observable behaviour exactly — the existing test-suite must still pass.

Behaviour spec:
{analysis}

Current module:
```{source_language}
{source_code}
```
{instructions}
Improve clarity, structure and idioms only. Output ONLY the refactored module."""

# ---- 4. REPAIR ----------------------------------------------------------------

REPAIR_SYSTEM = """You are a debugging expert. You are given code, the test-suite it must
satisfy, and the failing pytest output. You diagnose the root cause and produce a corrected
version of the code that makes the tests pass, without weakening behaviour. First think
briefly about the cause, then output the FULL corrected module in one code block."""

REPAIR_USER = """The {target_language} module below fails its test-suite.

Module under test:
```{target_language}
{code}
```

Test-suite (do NOT modify these tests):
```python
{tests}
```

pytest output:
```
{test_output}
```

Diagnose the failure and output the FULL corrected {target_language} module that makes the
tests pass. Output ONLY the corrected module in one code block."""


# ---- 4b. REPAIR ORACLE (test-side defect) -------------------------------------

REPAIR_TESTS_SYSTEM = """You are fixing a DEFECT in a pytest oracle — a bug in the TEST code
itself, not in the module under test. Typical defects: an undefined name (e.g. referencing
the JavaScript `Error` instead of using `pytest.raises(Exception)`), a bad/missing import, a
syntax error, or referencing a public name that does not exist in the source module.
Fix ONLY the defect. Do NOT weaken coverage, delete tests, or change expected values that
correctly reflect the source behaviour. Output ONLY the corrected pytest file in one block."""

REPAIR_TESTS_USER = """The pytest oracle below has a defect in the TEST code.

Source of truth ({source_language}) — expected values must reflect this:
```{source_language}
{source_code}
```

Module under test (target.py — assume this is correct, do not test private names):
```python
{code}
```

Current oracle (fix the defect in here):
```python
{tests}
```

pytest output showing the defect:
```
{test_output}
```

Output ONLY the corrected pytest file. Keep `import pytest` and `import target`,
use `pytest.raises(Exception)` for error cases, and reference only names that exist."""


def render(template: str, **kw) -> str:
    instr = kw.get("instructions", "")
    if instr:
        kw["instructions"] = f"\nAdditional instructions: {instr}\n"
    return template.format(**kw)


def is_migrate(mode: Mode) -> bool:
    return mode == Mode.MIGRATE
