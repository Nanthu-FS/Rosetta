# Rosetta: verification-first code migration with a local LLM

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-agent-1C3C3C)
![Docker](https://img.shields.io/badge/Docker-sandbox-2496ED?logo=docker&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-14-000000?logo=nextdotjs)
![License: MIT](https://img.shields.io/badge/License-MIT-green)

Rosetta translates a self-contained module into Python (**Migrate**) or cleans it up in its own language (**Refactor**), and then **proves the result is correct**. It writes a pytest suite from what the original code does, runs it in a sandbox, and keeps repairing until every test is green. The model runs locally through [Ollama](https://ollama.com). No cloud, no API keys.

An LLM that "ports your code" is a guess. An LLM whose port has to pass an executable test suite is an engine with a feedback loop.

## Demo

<!-- Add a short GIF of the timeline going analyze → oracle → port → run → repair → green: -->
<!-- ![Rosetta demo](docs/demo.gif) -->

Click **Sample** to load a small JavaScript money library and hit **Migrate & verify**.

## Highlights

- **Tests as the oracle:** the agent derives a behaviour spec, writes pytest from it, and only reports "verified" when the suite passes.
- **Verifies the verifier:** the generated tests are audited against the source before they're trusted.
- **Two-track repair:** a generated test can be buggy too (for example, a test that uses JavaScript's `Error` instead of a Python exception). Rosetta decides whether each failure lives in the test file or in the code, and repairs the right one. A broken test can't stall the loop, and working code is never "fixed" to satisfy a bad test.
- **LangGraph state machine** with every step streamed live to the UI over Server-Sent Events.

## How it works

```
ANALYZE  → derive a behaviour spec from the source (what it does, not how)
SPEC     → generate a pytest suite from that spec (the oracle)
GENERATE → migrate (→ Python) or refactor (same language)
RUN      → run pytest in a throwaway Docker container
DIAGNOSE → is the failure in the tests or in the code?
REPAIR   → fix the test file (NameError / import / syntax) or patch the code
           (logic / assertion), then RUN again until green or out of budget
```

A full diagram is in [docs/architecture.md](docs/architecture.md).

## Stack

| Layer | Tech |
|---|---|
| Model | Ollama · `qwen2.5-coder:14b` (configurable, fits in 16 GB of VRAM) |
| Orchestration | FastAPI · LangGraph · SSE streaming |
| Sandbox | One `python:3.12-slim` Docker container per run, memory- and time-capped; subprocess fallback |
| UI | Next.js 14 · Tailwind CSS · prism-react-renderer |

## Run it

**You need:** [Ollama](https://ollama.com) with a model pulled, Docker (or set `SANDBOX_BACKEND=subprocess`), Python 3.10+ and Node 18+.

```bash
ollama pull qwen2.5-coder:14b
```

**Backend**

```bash
cd backend
python -m venv .venv
. .venv/Scripts/activate        # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

**Frontend**

```bash
cd frontend
npm install
npm run dev     # http://localhost:3000
```

## Configuration (`backend/.env`)

| Variable | Default | Notes |
|---|---|---|
| `ROSETTA_MODEL` | `qwen2.5-coder:14b` | Any Ollama model |
| `MAX_REPAIR_ITERATIONS` | `6` | Repair attempts before giving up |
| `SANDBOX_BACKEND` | `docker` | `docker` or `subprocess` |
| `SANDBOX_IMAGE` | `python:3.12-slim` | Image used per run |
| `SANDBOX_TIMEOUT_SECONDS` | `60` | Hard timeout per test run |

## Scope and honest limits

- Works best on **self-contained logic** with predictable inputs and outputs: parsers, validators, algorithms, data transforms, utility libraries.
- It is not a whole-app converter. Code that depends on a GUI, network, database or threads has no clean pytest oracle without mocks.
- The Docker sandbox currently keeps network access on so `pip` can install pytest inside the container. Pre-baking pytest into the image would let it run fully offline.
- v1 targets Python. The sandbox is a pluggable interface, so Vitest, `go test` or `cargo test` runners can be added behind the same contract.

## What I learned

<!-- Optional: 2 or 3 lines in your own words. -->

## License

MIT
