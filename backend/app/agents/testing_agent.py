"""Agent 5: Testing Agent generating pytest cases and running them in the isolated Docker sandbox."""

from typing import Any, Dict

from app.agents.state import DebuggingState
from app.schemas.debug import TestExecutionReport
from app.services.docker_sandbox import DockerSandboxService
from app.services.llm_service import LLMService
from app.services.test_generator import generate_test_suite


class TestingAgent:
    """Generates normal, boundary, and edge-case tests and runs them in Docker."""

    def __init__(self, llm_service: LLMService, sandbox_service: DockerSandboxService) -> None:
        self.llm_service = llm_service
        self.sandbox_service = sandbox_service

    def run(self, state: DebuggingState) -> Dict[str, Any]:
        attempt = state.get("attempt", 1)
        code = state.get("corrected_code") or state["original_code"]
        run_tests = state.get("run_tests", True)

        test_code = generate_test_suite(code, self.llm_service)

        if not run_tests:
            report = TestExecutionReport(
                sandbox_available=False,
                sandbox_status="skipped",
                sandbox_message="Automated sandbox execution was skipped by request option.",
                generated_test_code=test_code,
            )
        else:
            # Verify candidate compiles before shipping to Docker pytest
            try:
                compile(code, "<submission>", "exec")
                report = self.sandbox_service.execute_tests(code, test_code)
            except SyntaxError as exc:
                report = TestExecutionReport(
                    sandbox_available=False,
                    sandbox_status="error",
                    sandbox_message=f"Candidate code still has SyntaxError at line {exc.lineno}: {exc.msg}.",
                    generated_test_code=test_code,
                    stderr=f"SyntaxError: {exc.msg} (line {exc.lineno})",
                )

        trace = list(state.get("agent_trace", []))
        trace.append(
            {
                "attempt": attempt,
                "agent_name": "Testing Agent",
                "status": report.sandbox_status,
                "summary": (
                    f"Sandbox status='{report.sandbox_status}': "
                    f"{report.passed_count}/{report.total_tests} passed. {report.sandbox_message}"
                ),
            }
        )

        return {
            "generated_test_code": test_code,
            "test_results": report.model_dump(),
            "agent_trace": trace,
        }
