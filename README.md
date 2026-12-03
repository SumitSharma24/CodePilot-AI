# CodePilot AI

**Autonomous AI-Powered Python Code Debugging and Optimization Agent**

CodePilot AI is a full-stack multi-agent Python debugging platform built for university CSE evaluation and developer productivity. Rather than wrapping a single chatbot prompt, it coordinates **six specialized LangGraph agents** alongside deterministic AST/compile/Pylint analysis, automated `pytest` test generation, an isolated Docker execution sandbox, side-by-side code comparison, beginner-friendly explanations, and persistent SQLite session history.

---

## Problem Statement

Students and junior developers frequently encounter syntax, runtime, and subtle logical bugs in Python (such as division by zero on empty inputs, mutable default arguments, missing return paths, and infinite loops). Existing tools either provide terse tracebacks without beginner explanations or rely on single-turn LLM chat responses that hallucinate fixes without compiling, testing, or isolating untrusted execution.

## Project Objectives

- Detect syntax, runtime, logical, and unsafe coding patterns automatically using deterministic static analysis (`compile()`, Python AST, Pylint) and optional LLM assistance.
- Explain issues in both technical terms and a dedicated **"Explain Like I'm a Beginner"** mode.
- Automatically generate intent-preserving fixes and display side-by-side diffs.
- Generate normal, boundary, and edge-case `pytest` test suites and run them inside a locked-down Docker sandbox.
- Enforce a bounded LangGraph retry loop (maximum 3 correction attempts) driven by validation feedback.
- Persist all debugging sessions in SQLite for replay, review, and deletion.
- Remain fully functional via deterministic local fallback when external LLM API keys are absent.

## Features

- **Monaco Python Editor**: Syntax highlighting, line numbers, `.py` file upload, formatting, copy, clear, sample demos, and `.py` download of corrected code.
- **Multi-Agent Pipeline (LangGraph)**: Coordinated `Orchestrator`, `Bug Detection`, `Code Analysis`, `Code Fixing`, `Testing`, and `Validation` agents sharing a typed state graph.
- **Side-by-Side Code Diff Viewer**: Monaco `DiffEditor` highlighting additions, removals, and modified lines.
- **Isolated Docker Sandbox**: `--network=none`, non-root UID `10001`, `--read-only`, CPU/memory/PID limits, strict timeout with container cleanup, and explicit refusal to execute arbitrary code on the host when Docker is unavailable.
- **Code Optimization Report**: Identifies nested loops, `range(len(...))`, string concatenation in loops, and missing type hints.
- **Debugging History & Dashboard**: Live metrics (total sessions, bugs detected, successful corrections, test success rate), search/filter, session reopening, and accessible modal delete confirmation.

## System Architecture & Agent Responsibilities

1. **Orchestrator Agent**: Initializes workflow state, routes execution through LangGraph, enforces `max_attempts = 3`, and generates optimization reports.
2. **Bug Detection Agent**: Runs `compile()`, AST visitors, and `pylint --from-stdin`, optionally enriched with structured LLM bug detection (`source="static_analysis"` vs `source="ai_model"`).
3. **Code Analysis Agent**: Produces technical root-cause analysis, edge-case lists, and beginner-friendly explanations with small examples.
4. **Code Fixing Agent**: Generates intent-preserving Python repairs and incorporates `retry_feedback` on failed validation retries.
5. **Testing Agent**: Generates `pytest` test suites (normal, boundary, edge cases) and executes them inside the Docker sandbox.
6. **Validation Agent**: Verifies compilation, clears residual high/critical static issues, evaluates test output, and distinguishes syntax validity, execution, test pass status, and logical verification.

## Technology Stack

- **Frontend**: React 18, Vite, Tailwind CSS v4, Monaco Editor (`@monaco-editor/react`), Axios, Lucide React, React Router DOM, Vitest + React Testing Library.
- **Backend**: Python 3.11+, FastAPI, Pydantic v2, Uvicorn, SQLAlchemy 2.x, SQLite.
- **AI / Multi-Agent**: LangGraph, LangChain (`langchain-core`, `langchain-openai`), OpenAI-compatible provider configuration with structured outputs and deterministic local fallback.
- **Static Analysis & Sandbox**: Python `ast`, `compile()`, Pylint, Pytest, Docker (`python:3.11-slim` non-root sandbox).

## Folder Structure

```text
CodePilot-AI/
├── backend/
│   ├── app/
│   │   ├── agents/        # 6 LangGraph agents & DebuggingState
│   │   ├── api/           # FastAPI routes (/api/debug, /api/analyze, /api/test, /api/sessions, /api/health)
│   │   ├── core/          # Settings, logging, custom exceptions
│   │   ├── database/      # SQLAlchemy engine (SQLite / PostgreSQL) & debugging_sessions model
│   │   ├── schemas/       # Pydantic request/response models
│   │   ├── services/      # Static analyzer, LLM service, Docker sandbox, test generator, optimizer
│   │   ├── utils/         # Unified diff & source validation helpers
│   │   └── main.py        # FastAPI app entry point
│   ├── tests/             # Pytest unit, workflow, security, DB, and API integration tests
│   ├── .python-version    # Pinned Python 3.11.11 runtime for Render
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── public/            # Static assets and _redirects SPA rewrite fallback
│   ├── src/
│   │   ├── components/    # Layout, Monaco editor, diff viewer, analysis, tests, optimization, dialog
│   │   ├── pages/         # Dashboard, Debugger, History, Docs, Settings
│   │   ├── services/      # Axios API client (uses VITE_API_BASE_URL)
│   │   ├── hooks/         # Theme management hook
│   │   └── data/          # Demo Python snippets
│   ├── package.json
│   └── .env.example
├── docker/
│   ├── Dockerfile.sandbox
│   └── sandbox-configuration.md
├── docs/
│   ├── architecture.md
│   ├── setup-guide.md
│   ├── api-documentation.md
│   └── project-report.md
├── docker-compose.yml
├── render.yaml
└── README.md
```

## Installation & Quick Start

See [docs/setup-guide.md](docs/setup-guide.md) for complete setup details.

### 1. Start the Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Start the Frontend

```powershell
cd frontend
npm install
copy .env.example .env
npm run dev
```

Visit `http://localhost:5173` (and `http://127.0.0.1:8000/docs` for Swagger API docs).

### 3. Configure the LLM (Optional)

Set `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL`, and optional `LLM_BASE_URL` in `backend/.env`. When `LLM_API_KEY` is omitted, CodePilot AI runs in deterministic static-analysis fallback mode.

### 4. Build the Docker Sandbox (Optional for Live Code Execution)

```powershell
docker build -f docker/Dockerfile.sandbox -t codepilot-python-sandbox:latest .
```

### 5. Execute Automated Tests

```powershell
# Backend tests
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend tests & production build
cd frontend
npm test
npm run build
```

## GitHub & Render Deployment

See [docs/setup-guide.md](docs/setup-guide.md) for step-by-step GitHub upload, Render Managed PostgreSQL, CORS, SPA rewrite (`/*` -> `/index.html`), and environment variable configuration.

- **Backend Service (Render)**: Root Directory `backend`, Build `pip install -r requirements.txt`, Start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Required variable names: `APP_ENV`, `DATABASE_URL`, `CORS_ORIGINS`, `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL`.
- **Frontend Static Site (Render)**: Root Directory `frontend`, Build `npm install && npm run build`, Publish Directory `dist`, Rewrite `/*` -> `/index.html`. Required variable name: `VITE_API_BASE_URL`.
- **Docker Sandbox Limitation on Render**: Standard Render Web Services do not provide a Docker daemon or Docker-in-Docker. Sandbox test execution safely reports `sandbox_status: "unavailable"` (`Fixed (Not Tested)`) on Render while static analysis, AI debugging, code diffs, optimizations, and PostgreSQL history continue to operate normally.

## Screenshots

- *Dashboard*: Workspace metrics, recent sessions, and quick-start navigation (capture locally at `http://localhost:5173/`).
- *Split-Screen Debugger*: Monaco Python editor, AST/AI bug cards, beginner mode toggle, side-by-side diff, and agent trace (capture locally at `http://localhost:5173/debugger`).
- *History & Settings*: Session search/reopen/delete modal and live health diagnostics.

## Limitations

- Docker must be installed and running on the host to execute generated `pytest` suites in isolation; otherwise sandbox execution is safely disabled.
- Deterministic local fallback repairs common syntax and AST bug patterns (missing colons, `=` in conditionals, mutable defaults, unguarded division, bare `except:`, `== None`), whereas complex domain-logic errors require a configured LLM API key.
- Automated tests evaluate generated test cases and cannot formally prove total program correctness across all inputs.

## Future Enhancements

- Multi-file Python project and virtual-environment dependency resolution inside ephemeral sandbox images.
- Streaming Server-Sent Events (SSE) progress updates per LangGraph node in the frontend UI.
- Support for user-supplied custom `pytest` specifications directly in the debugger UI.
