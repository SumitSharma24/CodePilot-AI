# CodePilot AI — REST API Documentation

Interactive OpenAPI / Swagger UI is served automatically at `/docs` when the FastAPI backend is running.

## Endpoints

### `GET /`
Root liveness check.
- **Response (`200`)**: `{ "service": "CodePilot AI", "version": "1.0.0", "status": "ok" }`

### `GET /api/health`
Reports database connectivity, LLM configuration status (without exposing secrets), and Docker sandbox readiness.

### `POST /api/analyze`
Runs deterministic static analysis (`compile()`, Python AST inspection, Pylint stdin check).
- **Request**: `{ "code": "def f(): return 1/0" }`
- **Response (`200`)**: `{ "syntax_valid": true, "bugs": [...], "pylint_warnings": [...], "metrics": {...} }`
- **Errors**: `422` for empty code; `400` for oversized source code (> 64 KB).

### `POST /api/debug`
Executes the full 6-agent LangGraph debugging workflow and persists the session to SQLite.
- **Request**:
  ```json
  {
    "code": "def average(nums):\n    return sum(nums) / len(nums)\n",
    "beginner_mode": true,
    "run_tests": true,
    "filename": "average.py"
  }
  ```
- **Response (`200`)**: Returns `session_id`, `status`, `original_code`, `corrected_code`, `unified_diff`, `detected_bugs`, `explanations`, `test_results`, `optimization_report`, `verification`, `attempts_used`, `max_attempts`, `agent_trace`, and `created_at`.

### `POST /api/test`
Executes generated or custom `pytest` test code inside the isolated Docker sandbox.
- **Request**: `{ "code": "...", "test_code": null }`
- **Response (`200`)**: `TestExecutionReport` including `sandbox_available`, `sandbox_status`, counts, `test_cases`, `stdout`, and `stderr`.

### `GET /api/sessions`
Returns stored debugging session summaries and aggregate dashboard metrics (`total_sessions`, `total_bugs_detected`, `successful_corrections`, `test_success_rate`).

### `GET /api/sessions/{session_id}`
Retrieves full persisted data for a single session (`404` if not found).

### `DELETE /api/sessions/{session_id}`
Deletes a session permanently from SQLite (`404` if not found).
