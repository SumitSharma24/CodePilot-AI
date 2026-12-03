"""Integration tests for FastAPI REST endpoints."""


def test_health_endpoints(client):
    root_res = client.get("/")
    assert root_res.status_code == 200
    assert root_res.json()["status"] == "ok"

    health_res = client.get("/api/health")
    assert health_res.status_code == 200
    data = health_res.json()
    assert data["database"] == "connected"
    assert "llm" in data
    assert "sandbox" in data


def test_invalid_empty_and_oversized_requests(client):
    empty_res = client.post("/api/debug", json={"code": "   "})
    assert empty_res.status_code == 422

    bad_analyze = client.post("/api/analyze", json={"code": ""})
    assert bad_analyze.status_code == 422

    oversized_code = "x = 1\n" * 20000
    big_res = client.post("/api/analyze", json={"code": oversized_code})
    assert big_res.status_code == 400


def test_analyze_debug_history_and_delete_flow(client):
    buggy_code = (
        "def average(nums):\n"
        "    return sum(nums) / len(nums)\n"
    )

    analyze_res = client.post("/api/analyze", json={"code": buggy_code})
    assert analyze_res.status_code == 200
    assert analyze_res.json()["syntax_valid"] is True
    assert len(analyze_res.json()["bugs"]) >= 1

    debug_res = client.post(
        "/api/debug",
        json={"code": buggy_code, "beginner_mode": True, "run_tests": True},
    )
    assert debug_res.status_code == 200
    payload = debug_res.json()
    session_id = payload["session_id"]
    assert "if not nums:" in payload["corrected_code"]
    assert len(payload["agent_trace"]) >= 6

    # Retrieve history list
    list_res = client.get("/api/sessions")
    assert list_res.status_code == 200
    list_data = list_res.json()
    assert list_data["total_sessions"] == 1
    assert list_data["sessions"][0]["session_id"] == session_id

    # Retrieve single session
    detail_res = client.get(f"/api/sessions/{session_id}")
    assert detail_res.status_code == 200
    assert detail_res.json()["original_code"] == buggy_code

    # Persist Browser WASM sandbox test results and confirm status updates to resolved
    wasm_report = {
        "sandbox_available": True,
        "sandbox_mode": "browser_wasm",
        "sandbox_status": "passed",
        "sandbox_message": "All 2/2 tests passed in Browser WASM.",
        "total_tests": 2,
        "passed_count": 2,
        "failed_count": 0,
        "error_count": 0,
        "test_cases": [],
        "generated_test_code": "def test_a(): pass",
        "stdout": "PASSED",
        "stderr": "",
        "execution_time_ms": 12.0,
    }
    update_res = client.post(f"/api/sessions/{session_id}/test-results", json=wasm_report)
    assert update_res.status_code == 200
    updated_body = update_res.json()
    assert updated_body["status"] == "resolved"
    assert updated_body["explanations"]["verification"]["tests_passed"] is True
    assert updated_body["explanations"]["verification"]["logically_verified"] is True

    # Delete session
    del_res = client.delete(f"/api/sessions/{session_id}")
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True

    # Confirm 404 after deletion
    missing_res = client.get(f"/api/sessions/{session_id}")
    assert missing_res.status_code == 404


def test_sandbox_endpoint_reports_cleanly(client):
    res = client.post("/api/test", json={"code": "def add(a, b):\n    return a + b\n"})
    assert res.status_code == 200
    body = res.json()
    assert "sandbox_status" in body
    assert body["sandbox_status"] in ("passed", "failed", "unavailable", "error", "timeout")
