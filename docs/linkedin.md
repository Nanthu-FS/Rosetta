Rosetta — verification-first code migration, running entirely on a local LLM.

Most "AI code translators" hand you a plausible guess. You still have to read every line and hope the behaviour survived the trip. Rosetta takes a different stance: a translation you cannot verify is not done.

The idea is to make tests the oracle. Given a self-contained module, Rosetta:

- analyses the source to derive a behaviour specification (what it does, not how)
- generates a pytest suite from that spec — the executable contract
- translates the module to Python (Migrate) or cleans it up in place (Refactor)
- runs the tests in a throwaway Docker sandbox
- reads the failures, diagnoses the root cause, and repairs — looping until the suite is green or a budget is reached

Two modes share the loop. Migrate ports across languages and proves the port against the generated oracle. Refactor runs the oracle against the original first, so the rewrite is provably behaviour-preserving rather than merely convincing.

The whole thing runs offline. The model is qwen2.5-coder:14b on Ollama, orchestrated as a LangGraph state machine behind FastAPI, streaming every step over Server-Sent Events into a Next.js cockpit: source and verified output side by side, the pytest oracle, and a live agent timeline showing analyse, generate, run, and repair as they happen.

It is honest about scope. Rosetta shines on self-contained logic with deterministic inputs and outputs — parsers, validators, algorithms, data transforms, utility libraries. It is not a whole-application converter. The sandbox layer is a pluggable interface, so Python today, with TypeScript, Go and Rust runners able to drop in behind the same contract.

Stack: Next.js, Tailwind, FastAPI, LangGraph, Ollama, Docker.

Building agentic systems that verify their own work, not just generate it, feels like the part that actually matters.

#LocalLLM #AIEngineering #LangGraph #Ollama #DeveloperTools #Agents
