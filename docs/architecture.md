# Rosetta — Architecture

## The verification-first loop (LangGraph state machine)

```mermaid
flowchart TD
    A([Source module + mode]) --> B[ANALYZE<br/>derive behaviour spec]
    B --> C[SPEC<br/>generate pytest oracle]
    C --> D{Mode?}
    D -->|Migrate| E[PORT<br/>source → Python]
    D -->|Refactor| F[REWRITE<br/>same language, behaviour-preserving]
    E --> G[RUN<br/>pytest in Docker sandbox]
    F --> G
    G --> H{All tests<br/>green?}
    H -->|Yes| I([DONE — verified])
    H -->|No, budget left| J{Defect in<br/>oracle or code?}
    J -->|Oracle: NameError /<br/>Import / Syntax| M[REPAIR ORACLE<br/>fix the test file]
    J -->|Code: logic /<br/>assertion failure| K[REPAIR CODE<br/>patch the module]
    M --> G
    K --> G
    H -->|No, budget exhausted| L([DONE — unverified])

    style I fill:#0e2a1f,stroke:#34E5A0,color:#34E5A0
    style L fill:#2a2410,stroke:#FFC15A,color:#FFC15A
    style G fill:#101a2e,stroke:#5B8CFF,color:#9bb4d6
```

## System layout

```mermaid
flowchart LR
    subgraph Browser["Cockpit · Next.js + Tailwind"]
        UI[4-pane cockpit<br/>source · output · oracle · timeline]
    end
    subgraph API["Orchestrator · FastAPI"]
        SSE[SSE stream /api/migrate]
        LG[LangGraph loop]
    end
    subgraph Local["Local machine"]
        OLL[Ollama<br/>qwen2.5-coder:14b]
        SBX[Docker sandbox<br/>python:3.12-slim · pytest]
    end

    UI -- POST source + mode --> SSE
    SSE --> LG
    LG -- chat completions --> OLL
    LG -- run tests --> SBX
    SBX -- TestResult --> LG
    LG -- live events --> SSE
    SSE -- analyze/spec/code/run/repair/done --> UI
```

## Why tests as the oracle

A bare LLM translation is an unverified guess. By generating an executable pytest suite
from a behaviour spec *first*, every candidate translation is checked against a concrete
contract. Failures are fed back as structured diagnostics, and the agent repairs until
the suite is green — turning "looks right" into "proven to pass N tests."

- **Migrate** anchors on the spec: the oracle is generated, then the Python port must satisfy it.
- **Refactor** anchors harder: the oracle is run against the *original* first (must be green),
  guaranteeing the rewrite is behaviour-preserving rather than merely plausible.
