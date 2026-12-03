"""Agent 6: Validation Agent verifying compilation, test results, bug resolution, and retry decisions."""

from typing import Any, Dict

from app.agents.state import DebuggingState
from app.services.static_analyzer import run_static_analysis


class ValidationAgent:
    """Validates corrected code and triggers bounded retries when fix or tests fail."""

    def run(self, state: DebuggingState) -> Dict[str, Any]:
        attempt = state.get("attempt", 1)
        max_attempts = state.get("max_attempts", 3)
        corrected_code = state.get("corrected_code", "")
        test_results = state.get("test_results", {})
        sandbox_status = test_results.get("sandbox_status", "unavailable")
        total_tests = int(test_results.get("total_tests", 0))
        passed_count = int(test_results.get("passed_count", 0))

        # 1. Re-run static analysis on candidate corrected code
        static_check = run_static_analysis(corrected_code)
        syntax_valid = static_check.syntax_valid
        residual_critical_or_high = [
            b for b in static_check.bugs if b.severity in ("critical", "high")
        ]

        execution_succeeded = bool(
            test_results.get("sandbox_available", False) and sandbox_status in ("passed", "failed")
        )
        tests_passed = bool(
            execution_succeeded
            and sandbox_status == "passed"
            and total_tests > 0
            and passed_count == total_tests
            and test_results.get("failed_count", 0) == 0
            and test_results.get("error_count", 0) == 0
        )

        # Strict verification invariant: never mark logically_verified or resolved unless
        # syntax compiles, high/critical static bugs are cleared, AND sandbox tests ran and passed.
        logically_verified = bool(syntax_valid and not residual_critical_or_high and tests_passed)

        retry_reasons = []
        if not syntax_valid:
            retry_reasons.append("Corrected code still fails Python compilation.")
        if residual_critical_or_high:
            titles = ", ".join(f"{b.title} (line {b.line_number})" for b in residual_critical_or_high[:4])
            retry_reasons.append(f"High/critical static issues remain in candidate fix: {titles}.")
        if sandbox_status in ("failed", "timeout", "error") and state.get("run_tests", True):
            stderr = (test_results.get("stderr") or "")[:500]
            stdout = (test_results.get("stdout") or "")[-500:]
            retry_reasons.append(f"Sandbox execution status='{sandbox_status}'. Details: {stderr or stdout}")

        should_retry = bool(retry_reasons) and attempt < max_attempts
        retry_feedback = "\n".join(retry_reasons) if should_retry else ""

        if not syntax_valid:
            final_status = "syntax_error"
            note = "Syntax errors remain in the candidate code."
        elif sandbox_status == "unavailable":
            final_status = "fixed_untested" if not residual_critical_or_high else "needs_review"
            note = (
                "Code compiles cleanly and static checks passed, but Docker sandbox is unavailable so runtime "
                "tests could not be executed. This session is NOT marked as tested."
                if not residual_critical_or_high
                else "High/critical static issues remain and Docker sandbox is unavailable for testing."
            )
        elif sandbox_status == "skipped":
            final_status = "fixed_untested" if not residual_critical_or_high else "needs_review"
            note = "Code compiles cleanly; sandbox test execution was skipped (not marked as tested)."
        elif tests_passed and not residual_critical_or_high:
            final_status = "resolved"
            note = (
                f"Code compiles, static critical/high issues are resolved, and {passed_count}/{total_tests} "
                "sandboxed tests passed. Passing generated tests does not prove all possible bugs are eliminated."
            )
        else:
            final_status = "needs_review"
            note = " ".join(retry_reasons) or "Review remaining static warnings and sandbox test failures."

        verification = {
            "syntax_valid": syntax_valid,
            "execution_succeeded": execution_succeeded,
            "tests_passed": tests_passed,
            "logically_verified": logically_verified,
            "verification_note": note,
        }

        trace = list(state.get("agent_trace", []))
        trace.append(
            {
                "attempt": attempt,
                "agent_name": "Validation Agent",
                "status": "retry_requested" if should_retry else final_status,
                "summary": (
                    f"Attempt {attempt}/{max_attempts}: syntax_valid={syntax_valid}, "
                    f"residual_high_critical={len(residual_critical_or_high)}, "
                    f"tests_passed={tests_passed}, should_retry={should_retry}."
                ),
            }
        )

        return {
            "verification": verification,
            "should_retry": should_retry,
            "retry_feedback": retry_feedback,
            "final_status": final_status,
            "validation_notes": note,
            "agent_trace": trace,
        }
