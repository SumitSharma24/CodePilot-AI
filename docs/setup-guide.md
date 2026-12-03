# CodePilot AI — Setup, Installation & Render Deployment Guide

## Prerequisites

- **Python**: 3.11+ (`backend/.python-version` pins `3.11.11` for Render; tested locally on Python 3.14.5)
- **Node.js**: 20+ and npm 10+
- **Docker** *(optional, required only for live isolated code execution)*: Docker Desktop or Docker Engine

---

## Local Development Setup

### 1. Backend Setup (SQLite Local Mode)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Edit `backend/.env` if you want to enable a live LLM provider (`LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL`, optional `LLM_BASE_URL`). Leave `LLM_API_KEY` blank to run in **Deterministic Static-Analysis Fallback Mode**. By default, `DATABASE_URL` uses local SQLite (`sqlite:///./codepilot.db`) and `CORS_ORIGINS` allows `http://localhost:5173,http://127.0.0.1:5173`.

Start the backend server:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Swagger UI documentation is available at `http://127.0.0.1:8000/docs`.

### 2. Frontend Setup

```powershell
cd frontend
npm install
copy .env.example .env
npm run dev
```

Open `http://localhost:5173` in your browser. In local dev, setting `VITE_API_BASE_URL` in `frontend/.env` sends Axios requests directly to your backend URL, or leaving it empty uses Vite's `/api` dev proxy.

### 3. Docker Sandbox Setup (Optional for Isolated Execution)

Build the locked-down Python sandbox image from the project root:

```powershell
docker build -f docker/Dockerfile.sandbox -t codepilot-python-sandbox:latest .
```

If Docker is not installed or stopped, the backend safely refuses unsafe host execution and marks sandbox status as `unavailable`.

### 4. Running Automated Tests

```powershell
# Backend tests
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend tests & production build
cd frontend
npm test
npm run build
```

---

## GitHub Upload Instructions

Verify that `.gitignore` excludes `.env`, `backend/.env`, `frontend/.env`, `*.db`, `.venv/`, `node_modules/`, and `dist/` before staging files:

```powershell
cd "C:\Users\Sumit Sharma\.gemini\antigravity\scratch\CodePilot-AI"
git init
git status
git add .
git commit -m "Prepare CodePilot AI for Render deployment"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```

---

## Deploying to Render

You can deploy via the included [render.yaml](../render.yaml) Blueprint or configure the services manually in the Render Dashboard.

### 1. Render Managed PostgreSQL

Create a Render PostgreSQL database (e.g., `codepilot-db`). Copy its **Internal Database URL** (or External URL if needed).
- `backend/requirements.txt` includes `psycopg[binary]` (for SQLAlchemy 2.1's default `psycopg` dialect) and `psycopg2-binary`.
- `backend/app/database/session.py` automatically normalizes `postgres://` URLs to `postgresql://` for SQLAlchemy 2.x and initializes the `debugging_sessions` table on startup.

### 2. Render Backend Web Service

- **Root Directory**: `backend`
- **Runtime**: Python (`3.11.11` from `backend/.python-version`)
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path**: `/api/health`
- **Required Environment Variable NAMES**:
  - `APP_ENV`
  - `DATABASE_URL`
  - `CORS_ORIGINS` *(set to your Render Static Site HTTPS URL, no wildcards)*
  - `LLM_PROVIDER`
  - `LLM_API_KEY` *(optional; leave empty for static AST fallback)*
  - `LLM_MODEL`
  - `LLM_BASE_URL` *(optional, for OpenAI-compatible providers)*

### 3. Render Frontend Static Site

- **Root Directory**: `frontend`
- **Build Command**: `npm install && npm run build`
- **Publish Directory**: `dist`
- **Required Environment Variable NAME**:
  - `VITE_API_BASE_URL` *(set to your deployed Render Backend Web Service HTTPS URL, e.g. `https://<backend-service>.onrender.com`, before triggering the build)*
- **SPA Routing Rewrite Rule** (under **Redirects/Rewrites** in Render Dashboard, or preconfigured in `render.yaml`):
  - **Source**: `/*`
  - **Destination**: `/index.html`
  - **Action**: `Rewrite`
  *(This ensures refreshing `/debugger`, `/history`, `/docs`, or `/settings` serves the React app instead of a 404.)*

### 4. Post-Deploy CORS Update

Once the Render Static Site URL is created, set `CORS_ORIGINS` on the Render Backend service to that exact HTTPS origin (for example `https://<frontend-site>.onrender.com`) so browser API requests succeed.

### 5. Docker Sandbox Limitation on Standard Render

Standard Render Web Services run inside unprivileged containers without a Docker daemon or Docker-in-Docker access. Consequently, live Docker test execution is unavailable on standard Render (`sandbox_status: "unavailable"` and UI status `Fixed (Not Tested)`), and CodePilot AI will never fall back to unsafe host execution. Static AST/Pylint analysis, AI debugging, side-by-side diffs, optimization reports, and PostgreSQL history all function normally on Render.
