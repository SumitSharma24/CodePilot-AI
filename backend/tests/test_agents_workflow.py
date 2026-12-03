"""Tests for the 6-agent LangGraph workflow, retry limits, and LLM failure fallback."""

from unittest.mock import MagicMock

from app.agents.orchestrator import OrchestratorAgent
from app.core.config import Settings
from app.schemas.debug import TestExecutionReport
from app.services.docker_sandbox import DockerSandboxService
from app.services.llm_service import LLMService


def test_workflow_with_missing_llm_credentials(fallback_settings):
    """Workflow runs cleanly in static_fallback mode when LLM_API_KEY is missing."""
    code = "def average(nums):\n    return sum(nums) / len(nums)\n"
    orchestrator = OrchestratorAgent(settings=fallback_settings)
    state = orchestrator.run_workflow(code=code, beginner_mode=True, run_tests=False)

    assert state["analysis_mode"] == "static_fallback"
    assert state["syntax_valid"] is True
    assert "if not nums:" in state["corrected_code"]
    assert state["explanations"]["beginner_summary"]
    agent_names = [step["agent_name"] for step in state["agent_trace"]]
    assert "Orchestrator Agent" in agent_names
    assert "Bug Detection Agent" in agent_names
    assert "Code Analysis Agent" in agent_names
    assert "Code Fixing Agent" in agent_names
    assert "Testing Agent" in agent_names
    assert "Validation Agent" in agent_names


def test_workflow_handles_failed_ai_response_gracefully():
    """If LLM client raises an exception or returns invalid data, fallback succeeds."""
    settings = Settings(LLM_PROVIDER="openai", LLM_API_KEY="sk-fake-key-for-test", LLM_MODEL="gpt-4o-mini")
    llm_service = LLMService(settings)
    llm_service._build_chat_model = MagicMock(side_effect=RuntimeError("Simulated API outage"))

    sandbox = DockerSandboxService(settings)
    sandbox.execute_tests = MagicMock(
        return_value=TestExecutionReport(
            sandbox_available=True,
            sandbox_status="passed",
            sandbox_message="Mocked sandbox tests passed.",
            total_tests=2,
            passed_count=2,
            failed_count=0,
        )
    )

    orchestrator = OrchestratorAgent(settings=settings, llm_service=llm_service, sandbox_service=sandbox)
    state = orchestrator.run_workflow("def add(a, b)\n    return a + b\n", beginner_mode=True, run_tests=True)

    assert state["syntax_valid"] is False  # Original had syntax error
    assert state["verification"]["syntax_valid"] is True  # Fixed code compiles
    assert state["final_status"] == "resolved"
    assert "sk-fake-key-for-test" not in state["llm_status"]
    assert "Simulated API outage" not in state["llm_status"]


def test_workflow_retry_limit_stops_at_three():
    """Repeated sandbox test failures trigger retries and stop strictly at max_attempts=3."""
    settings = Settings(LLM_PROVIDER="none", LLM_API_KEY="", MAX_FIX_ATTEMPTS=3)
    sandbox = DockerSandboxService(settings)
    sandbox.execute_tests = MagicMock(
        return_value=TestExecutionReport(
            sandbox_available=True,
            sandbox_status="failed",
            sandbox_message="AssertionError in test_edge_case",
            total_tests=2,
            passed_count=1,
            failed_count=1,
            stderr="AssertionError: expected 0, got None",
        )
    )

    orchestrator = OrchestratorAgent(settings=settings, sandbox_service=sandbox)
    state = orchestrator.run_workflow("def wrong_return(x):\n    return None\n", run_tests=True)

    assert state["attempt"] == 3
    assert sandbox.execute_tests.call_count == 3
    assert state["final_status"] == "needs_review"
    assert state["verification"]["tests_passed"] is False


def test_workflow_passes_after_retry_correction():
    """First attempt fails in sandbox, retry fixes or re-runs and succeeds on attempt 2."""
    settings = Settings(LLM_PROVIDER="none", LLM_API_KEY="", MAX_FIX_ATTEMPTS=3)
    sandbox = DockerSandboxService(settings)

    first_fail = TestExecutionReport(
        sandbox_available=True,
        sandbox_status="failed",
        sandbox_message="ZeroDivisionError on zero input",
        total_tests=2,
        passed_count=1,
        failed_count=1,
        stderr="ZeroDivisionError: division by zero",
    )
    second_pass = TestExecutionReport(
        sandbox_available=True,
        sandbox_status="passed",
        sandbox_message="All 2/2 sandboxed tests passed.",
        total_tests=2,
        passed_count=2,
        failed_count=0,
    )
    sandbox.execute_tests = MagicMock(side_effect=[first_fail, second_pass])

    orchestrator = OrchestratorAgent(settings=settings, sandbox_service=sandbox)
    state = orchestrator.run_workflow("def div(a, b):\n    return a / b\n", run_tests=True)

    assert state["attempt"] == 2
    assert state["final_status"] == "resolved"
    assert state["verification"]["tests_passed"] is True
