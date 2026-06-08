# Rosetta

**Verification-first AI code migration & refactoring — powered by a local LLM.**

Rosetta translates a self-contained module into Python (Migrate) or cleans it up in
its own language (Refactor) — and *proves the result is correct* by generating a
pytest oracle and iterating in a sandbox until every test is green. No cloud, no API
keys: the model runs locally via [Ollama](https://ollama.com).

The core idea: an LLM that "ports your code" is a guess. An LLM whose port must pass a
generated, executable test-suite is an **engine with a feedback loop**. Tests are the
oracle; the agent repairs until the oracle is satisfied.

---

## The loop

```
ANALYZE  → derive a behaviour spec from the source (what it does, not how)
SPEC     → generate a pytest suite from that spec (the oracle)
GENERATE → migrate (→ Python) or refactor (in place)
RUN      → execute pytest in a throwaway Docker sandbox
DIAGNOSE → classify the failure: oracle defect vs. code defect
REPAIR   → fix the test-suite (NameError/Import/Syntax) OR patch the code
           (logic/assertion), then RUN again — until green or budget reached
```

**Two-track repair.** A generated oracle can itself be buggy (e.g. a test referencing the
JavaScript `Error` instead of a Python exception). Rosetta classifies each failure: defects
that live in the test file are repaired on the *oracle* track, while logic and assertion
failures are repaired on the *code* track — so a flawed test can't stall the loop forever,
and the code track is never tricked into "fixing" working code to satisfy a broken test.

Built as a [LangGraph](https://langchain-ai.github.io/langgraph/) state machine; every
node streams live to the cockpit over Server-Sent Events.

## Stack

| Layer    | Tech |
|----------|------|
| Model    | Ollama · `qwen2.5-coder:14b` (configurable; fits 16 GB VRAM) |
| Orchestration | FastAPI + LangGraph, SSE streaming |
| Sandbox  | `python:3.12-slim` Docker container per run (no network, mem-capped); subprocess fallback |
| Cockpit  | Next.js 14 + Tailwind, `prism-react-renderer`, Geist |

## Quickstart

### Prerequisites
- [Ollama](https://ollama.com) running locally, with a model pulled:
  ```bash
  ollama pull qwen2.5-coder:14b
  ```
- **Docker** (for the isolated sandbox). Without it, set `SANDBOX_BACKEND=subprocess`.
- Python 3.10+ and Node 18+.

### Backend
```bash
cd backend
python -m venv .venv && . .venv/Scripts/activate   # Windows
# source .venv/bin/activate                          # macOS/Linux
pip install -r requirements.txt
cp .env.example .env          # adjust model / sandbox if needed
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev     # http://localhost:3000
```

Open the cockpit, click **Sample** to load a tiny JavaScript money library, and hit
**Migrate & verify**. Watch the timeline run analyze → oracle → port → run → repair
until the suite goes green.

## Configuration (`backend/.env`)

| Variable | Default | Notes |
|----------|---------|-------|
| `ROSETTA_MODEL` | `qwen2.5-coder:14b` | Any Ollama model |
| `MAX_REPAIR_ITERATIONS` | `6` | Repair attempts before giving up |
| `SANDBOX_BACKEND` | `docker` | `docker` or `subprocess` |
| `SANDBOX_IMAGE` | `python:3.12-slim` | Image used per run |
| `SANDBOX_TIMEOUT_SECONDS` | `60` | Hard timeout per test run |

## Scope & honest limits

Rosetta shines on **self-contained logic** with deterministic inputs→outputs: parsers,
validators, algorithms, data transforms, utility libraries. It is *not* a whole-app
converter — code that depends on a GUI, network, database, or real-time/threaded
behaviour has no clean pytest oracle and won't verify without mocks.

v1 runs a **Python** target runner. The sandbox layer is a pluggable interface, so
TypeScript (Vitest), Go (`go test`) and Rust (`cargo test`) runners can drop in behind
the same contract.

## License
MIT
