# University Project Report: CodePilot AI
**Autonomous AI-Powered Python Code Debugging and Optimization Agent**

---

## 1. Abstract

Software debugging remains one of the most time-consuming stages of programming education and software development. Conventional linters report terse warnings without contextual fixes, whereas standalone chat assistants frequently suggest unverified patches and cannot safely execute untrusted code. **CodePilot AI** addresses these gaps by implementing a six-agent debugging pipeline coordinated through **LangGraph** on a **FastAPI** backend and presented through a **React + Monaco Editor** developer workspace. The system combines deterministic Python AST, `compile()`, and Pylint inspection with structured LLM reasoning, automated `pytest` generation, a hardened **Docker execution sandbox**, a bounded retry loop (maximum three attempts), and persistent **SQLite** session storage. When external LLM credentials or Docker are unavailable, CodePilot AI degrades gracefully to deterministic local analysis and explicitly refuses unsafe host code execution.

## 2. Introduction

Learning Python involves diagnosing syntax errors, runtime exceptions (`ZeroDivisionError`, `IndexError`), and subtle semantic pitfalls (mutable default arguments, bare `except` clauses, unreachable statements, and infinite loops). CodePilot AI automates the cycle of **Detect -> Analyze -> Fix -> Test -> Validate -> Optimize** inside an interactive web dashboard designed for students and evaluators.

## 3. Problem Statement

Existing debugging workflows suffer from three limitations:
1. **Fragmented Tooling**: Students switch manually between editors, terminal linters, test runners, and documentation.
2. **Unverified AI Suggestions**: Generic LLM chatbots generate plausible-looking code without executing tests or tracking retry feedback.
3. **Execution Risk**: Running arbitrary user-submitted code directly via `exec()`, `eval()`, or host `subprocess` exposes the server to security vulnerabilities and resource exhaustion.

## 4. Existing System

- **Standard IDEs & Linters (Pylint, Flake8)**: Accurate deterministic static checks, but lack automated intent-preserving patches, side-by-side diffs, and beginner explanations.
- **Single-Prompt AI Chatbots**: Helpful for prose explanations, but stateless, prone to formatting drift, and disconnected from isolated test execution and structured verification.

## 5. Proposed System

CodePilot AI introduces a stateful, multi-agent debugging architecture:
- **Deterministic Static Engine** (`compile()`, AST visitor, Pylint stdin check) paired with optional **Structured LLM Inference** (`langchain-openai` / OpenAI-compatible API).
- **Six Specialized LangGraph Agents** sharing a typed `DebuggingState` with conditional retry routing capped at three attempts.
- **Isolated Docker Sandbox** enforcing `--network=none`, `--read-only`, `--user=10001:10001`, `--cap-drop=ALL`, CPU/memory/PID caps, and forced container removal on timeout.
- **Modern Developer UI** with Monaco Editor, Monaco DiffEditor, Beginner Mode ("Explain Like I'm a Beginner"), Agent Trace viewer, and SQLite-backed history.

## 6. Objectives

1. Automate Python bug detection across syntax, runtime, logical, and security categories.
2. Provide dual-level explanations (technical + beginner-friendly).
3. Generate corrected code and side-by-side comparisons while preserving original functionality.
4. Generate and execute `pytest` test cases inside an isolated Docker container.
5. Enforce strict validation semantics and bounded retries (max 3).
6. Persist debugging history reliably in SQLite via SQLAlchemy ORM.

## 7. Literature Review (Placeholder for Genuine References)

> *Note for Student Author*: Insert verified academic citations from IEEE Xplore, ACM Digital Library, or peer-reviewed venues covering the following topics before final university submission:
- `[1]` *Automated Program Repair (APR) and AST-based static fault localization* — [Insert verified reference].
- `[2]` *Large Language Models for automated code repair and test generation* — [Insert verified reference].
- `[3]` *Multi-agent orchestration frameworks (LangGraph / stateful agent workflows)* — [Insert verified reference].
- `[4]` *Containerized sandboxing and resource isolation for untrusted code execution* — [Insert verified reference].

## 8. System Requirements

### Software Requirements
- Python 3.11+ (verified on Python 3.14.5), FastAPI, Uvicorn, SQLAlchemy, LangGraph, LangChain, Pylint, Pytest.
- Node.js 20+, React 18, Vite, Tailwind CSS v4, Monaco Editor, Axios, React Router.
- SQLite 3 (bundled with Python) and Docker Engine (optional, for live sandbox execution).

### Hardware Requirements
- Standard dual-core processor (x64/ARM64), 4 GB+ RAM, 1 GB free disk space.

## 9. System Architecture

Refer to [architecture.md](architecture.md) for the component diagram showing the React frontend, FastAPI REST layer, LangGraph 6-agent graph, SQLite database, and Docker sandbox boundary.

## 10. Data Flow Diagram

1. **Level 0 (Context)**: User submits Python code -> CodePilot AI -> User receives bug report, explanations, diff, test results, and optimization report.
2. **Level 1**:
   - `Frontend Editor` -> `POST /api/debug` -> `FastAPI Validation`
   - `Orchestrator` -> `BugDetectionAgent` -> `CodeAnalysisAgent` -> `CodeFixingAgent` -> `TestingAgent` -> `ValidationAgent`
   - `ValidationAgent` -> *(if failed & attempt < 3)* -> `CodeFixingAgent`
   - `Orchestrator` -> `OptimizationService` -> `SQLite (debugging_sessions)` -> `JSON DebugResponse`

## 11. Agent Workflow

1. **Orchestrator Agent**: Initializes `DebuggingState` (`attempt=1`, `max_attempts=3`) and coordinates graph transitions.
2. **Bug Detection Agent**: Runs `compile()`, AST inspection, Pylint stdin analysis, and optional AI bug detection.
3. **Code Analysis Agent**: Generates technical analysis, edge-case list, and beginner-friendly explanations.
4. **Code Fixing Agent**: Applies syntax/AST patches or LLM repairs using `retry_feedback` when retrying.
5. **Testing Agent**: Generates `pytest` test cases (normal, boundary, edge cases) and invokes `DockerSandboxService`.
6. **Validation Agent**: Checks compilation, residual critical/high static bugs, and test pass counts, deciding between retry and finalization.

## 12. Implementation

- **Backend**: Modular FastAPI application under `backend/app/` with Pydantic v2 validation, centralized `LLMService`, `DockerSandboxService`, and SQLAlchemy `DebuggingSession` model.
- **Frontend**: Responsive dark-first React SPA under `frontend/src/` using `@monaco-editor/react` (`Editor` and `DiffEditor`), native accessible `<dialog>` confirmations, and Axios API integration.

## 13. Testing

Automated test suites verify:
- Deterministic static analysis (valid code, syntax error, division by zero, empty list, infinite loop, mutable default, inconsistent returns).
- LangGraph multi-agent workflow (missing LLM credentials fallback, simulated LLM outage handling, retry loop stopping at 3 attempts, retry success on attempt 2).
- Sandbox security (refusal of host execution when Docker is absent, Docker security flags verification, infinite-loop timeout + `docker rm -f` cleanup, secret isolation).
- SQLite persistence and REST API integration (`/`, `/api/health`, `/api/analyze`, `/api/debug`, `/api/test`, `/api/sessions`, `/api/sessions/{id}`).
- Frontend component rendering and debugging workflow via Vitest + React Testing Library, plus live Vite-to-FastAPI proxy end-to-end verification.

## 14. Results

All implemented backend unit/integration tests, frontend unit tests, production Vite build, and live frontend-backend proxy tests executed cleanly against the current codebase. On hosts without Docker installed, the sandbox service accurately reports `unavailable` without unsafe fallback; on hosts without `LLM_API_KEY`, the static fallback pipeline detects, explains, and fixes supported Python bug patterns deterministically.

## 15. Limitations

- Live execution of generated tests requires Docker Engine and the built `codepilot-python-sandbox` image.
- Local fallback fixes cover targeted syntax and AST patterns; deep semantic repairs require an external LLM API key.
- Single-module focus (multi-file package resolution is outside current scope).

## 16. Future Scope

- Real-time Server-Sent Events (SSE) streaming of agent node progress.
- Multi-file repository debugging and custom dependency caching in sandbox images.
- Support for additional languages (JavaScript/TypeScript, C++) via modular language plugins.

## 17. Conclusion

CodePilot AI demonstrates a practical, secure, and extensible multi-agent software engineering system. By combining LangGraph state orchestration, deterministic static analysis, structured LLM integration, isolated Docker execution, and an approachable developer interface, it fulfills both academic rigor and real-world debugging utility.
