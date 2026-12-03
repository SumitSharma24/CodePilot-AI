# CodePilot AI — System Architecture

## 1. High-Level Overview

CodePilot AI is a full-stack multi-agent Python debugging platform built with a React + Vite frontend, a FastAPI + SQLAlchemy backend, a LangGraph multi-agent orchestration layer, and an isolated Docker execution sandbox.

```
+---------------------------+          HTTP / JSON          +---------------------------------+
|   React + Vite Frontend   | <---------------------------> |      FastAPI REST Backend       |
|  - Monaco Code Editor     |                               |  - Pydantic Schema Validation   |
|  - Monaco DiffEditor      |                               |  - SQLite / SQLAlchemy ORM      |
|  - Beginner Learning UI   |                               |  - Centralized LLM Service      |
+---------------------------+                               +----------------+----------------+
                                                                             |
                                                                             v
                                                            +----------------+----------------+
                                                            |   LangGraph StateGraph Engine   |
                                                            |  1. Orchestrator Agent          |
                                                            |  2. Bug Detection Agent         |
                                                            |  3. Code Analysis Agent         |
                                                            |  4. Code Fixing Agent           |
                                                            |  5. Testing Agent               |
                                                            |  6. Validation Agent            |
                                                            +----------------+----------------+
                                                                             |
                                                                (Bounded Retry <= 3)
                                                                             |
                                                                             v
                                                            +----------------+----------------+
                                                            |  Isolated Docker Sandbox        |
                                                            |  --network=none --read-only     |
                                                            |  --user=10001:10001 --cap-drop  |
                                                            +---------------------------------+
```

## 2. Six-Agent LangGraph Workflow

All six agents operate on a shared `DebuggingState` (`backend/app/agents/state.py`):

1. **Orchestrator Agent (`orchestrator.py`)**: Initializes state, tracks attempt counters (`attempt = 1`, `max_attempts = 3`), manages conditional retry routing, and generates the final optimization report.
2. **Bug Detection Agent (`bug_detector.py`)**: Runs deterministic Python `compile()`, AST pattern visitors (`_ASTBugVisitor`), and `pylint --from-stdin`, then optionally merges LLM-detected logical/edge-case bugs. Static findings (`source="static_analysis"`) are strictly distinguished from AI findings (`source="ai_model"`).
3. **Code Analysis Agent (`code_analyzer.py`)**: Explains intended behavior, edge cases, and root causes in both technical language and beginner-friendly English ("Explain Like I'm a Beginner").
4. **Code Fixing Agent (`code_fixer.py`)**: Produces intent-preserving repairs via deterministic AST/syntax patches and/or LLM structured outputs, incorporating `retry_feedback` from failed validation attempts.
5. **Testing Agent (`testing_agent.py`)**: Generates a `pytest` test file covering normal, boundary, and edge-case inputs and dispatches it to `DockerSandboxService`.
6. **Validation Agent (`validation_agent.py`)**: Re-verifies compilation, critical static findings, and sandbox test execution, explicitly separating `syntax_valid`, `execution_succeeded`, `tests_passed`, and `logically_verified`. Triggers a retry edge if issues remain and `attempt < 3`.

## 3. Security Isolation Model

Arbitrary user Python code is **never** executed via `exec()`, `eval()`, or host `subprocess`. If Docker is unavailable or the sandbox image is missing, CodePilot AI returns `sandbox_status: "unavailable"` with an explicit notice instead of falling back to unsafe host execution.
