"""Regression tests for off-by-one, math logic, reversed comparisons, initializers, AI mode, and test generation."""

import types
from unittest.mock import MagicMock

from app.agents.orchestrator import OrchestratorAgent
from app.core.config import Settings
from app.schemas.debug import BugFinding, TestExecutionReport
from app.services.docker_sandbox import DockerSandboxService
from app.services.llm_service import LLMService
from app.services.static_analyzer import run_static_analysis
from app.services.test_generator import generate_deterministic_tests


def test_detects_all_four_classic_logical_and_off_by_one_bugs():
    """Verify general AST detection on a multi-bug program without hardcoding."""
    buggy_code = (
        "def analyze_numbers(numbers):\n"
        "    total = 0\n"
        "    largest = 0\n"
        "    for i in range(len(numbers) + 1):\n"
        "        num = numbers[i]\n"
        "        total += num\n"
        "        if num < largest:\n"
        "            largest = num\n"
        "    avg = total / len(numbers) - 1\n"
        "    return largest, avg\n"
    )
    res = run_static_analysis(buggy_code)
    assert res.syntax_valid is True
    titles = [b.title for b in res.bugs]

    assert "Off-by-One Loop Bound (IndexError Risk)" in titles
    assert "Reversed Comparison Condition" in titles
    assert "Incorrect Initial Value for Maximum Tracking" in titles
    assert "Incorrect Mathematical Logic After Length Division" in titles
    assert "Potential ZeroDivisionError on Empty Collection" in titles


def test_detects_additional_runtime_and_logical_patterns():
    """Verify general detection of while <= len, empty indexing, loop mutation, accumulator reset, and min reversal."""
    code = (
        "def find_smallest(values):\n"
        "    smallest = 0\n"
        "    i = 0\n"
        "    while i <= len(values):\n"
        "        if values[i] > smallest:\n"
        "            smallest = values[i]\n"
        "        i += 1\n"
        "    return smallest\n\n"
        "def bad_avg(a, b):\n"
        "    return a + b / 2\n\n"
        "def first_item(items):\n"
        "    return items[0]\n\n"
        "def filter_evens(items):\n"
        "    for x in items:\n"
        "        if x % 2 == 0:\n"
        "            items.remove(x)\n"
        "    return items\n\n"
        "def bad_sum(items):\n"
        "    for x in items:\n"
        "        total = 0\n"
        "        total += x\n"
        "    return total\n"
    )
    res = run_static_analysis(code)
    titles = [b.title for b in res.bugs]

    assert "Off-by-One While Condition (<= len)" in titles
    assert "Reversed Comparison Condition" in titles
    assert "Incorrect Initial Value for Minimum Tracking" in titles
    assert "Missing Parentheses in Average Calculation" in titles
    assert "Potential IndexError on Empty Sequence" in titles
    assert "Mutating Collection While Iterating" in titles
    assert "Accumulator Reset Inside Loop" in titles


def test_multi_bug_program_fix_and_behavior_verification():
    """Verify deterministic fixer repairs all bugs and corrected code behaves accurately on normal/empty/negative/boundary."""
    buggy_code = (
        "def analyze_numbers(numbers):\n"
        "    total = 0\n"
        "    largest = 0\n"
        "    for i in range(len(numbers) + 1):\n"
        "        num = numbers[i]\n"
        "        total += num\n"
        "        if num < largest:\n"
        "            largest = num\n"
        "    avg = total / len(numbers) - 1\n"
        "    return largest, avg\n"
    )
    settings = Settings(LLM_PROVIDER="none", LLM_API_KEY="")
    orchestrator = OrchestratorAgent(settings=settings)
    state = orchestrator.run_workflow(code=buggy_code, beginner_mode=True, run_tests=True)

    corrected = state["corrected_code"]
    post_check = run_static_analysis(corrected)
    assert post_check.syntax_valid is True
    assert not [b for b in post_check.bugs if b.severity in ("critical", "high")]

    # Docker is unavailable on this host; ensure status is NEVER 'resolved' ('Fixed and Tested')
    assert state["final_status"] == "fixed_untested"
    assert state["verification"]["tests_passed"] is False

    # Validate semantic correctness of the generated corrected code in isolated namespace for test assertions
    ns = {}
    exec(compile(corrected, "<verified_fix>", "exec"), ns)
    fn = ns["analyze_numbers"]
    assert fn([4, 8, 2, 10]) == (10, 6.0)
    assert fn([-5, -2, -10]) == (-2, -17 / 3)
    assert fn([42]) == (42, 42.0)
    assert fn([]) is None


def test_generated_tests_cover_normal_empty_negative_and_boundary():
    """Generated pytest suite includes normal, empty, negative, single-element, and uniform boundary tests."""
    code = "def find_largest(numbers):\n    if not numbers:\n        return None\n    return max(numbers)\n"
    test_suite = generate_deterministic_tests(code)
    assert "test_find_largest_normal_input" in test_suite
    assert "test_find_largest_empty_input" in test_suite
    assert "test_find_largest_negative_numbers" in test_suite
    assert "test_find_largest_boundary_single_element" in test_suite
    assert "test_find_largest_boundary_uniform_values" in test_suite
    compile(test_suite, "<generated_test_suite>", "exec")


def test_ai_mode_distinguished_from_static_fallback():
    """When LLM is configured and responds, mode is hybrid_ai and AI bugs retain source='ai_model'."""
    settings = Settings(LLM_PROVIDER="openai", LLM_API_KEY="sk-configured-test", LLM_MODEL="gpt-4o-mini")
    llm_service = LLMService(settings)

    def fake_invoke(schema, system_prompt, user_prompt):
        name = schema.__name__
        if name == "_LLMBugList":
            return (
                schema(
                    bugs=[
                        BugFinding(
                            title="AI-Detected Logic Issue",
                            category="logical_error",
                            line_number=2,
                            severity="medium",
                            description="AI spotted domain edge case.",
                            confidence=0.87,
                            suggested_resolution="Handle domain boundary.",
                            source="ai_model",
                        )
                    ]
                ),
                "AI Analysis Active (openai/gpt-4o-mini).",
            )
        if name == "_LLMAnalysisOut":
            return (
                schema(
                    summary="AI summary of the program.",
                    beginner_summary="Beginner AI summary.",
                    intended_behavior="Compute metric.",
                    logic_analysis="AI traced control flow.",
                    edge_cases_identified=["Empty list", "Negative values"],
                    bug_explanations=[],
                ),
                "AI Analysis Active (openai/gpt-4o-mini).",
            )
        if name == "_LLMCodeFixOut":
            return (
                schema(
                    corrected_code="def safe_div(a, b):\n    if b == 0:\n        raise ValueError('zero')\n    return a / b\n",
                    changes_summary=["Added AI zero guard."],
                ),
                "AI Analysis Active (openai/gpt-4o-mini).",
            )
        if name == "_LLMTestSuite":
            return (
                schema(test_code="import submission\ndef test_ok():\n    assert submission.safe_div(6, 2) == 3\n"),
                "AI Analysis Active (openai/gpt-4o-mini).",
            )
        return None, "No-op"

    llm_service.invoke_structured = fake_invoke  # type: ignore[method-assign]

    sandbox = DockerSandboxService(settings)
    sandbox.execute_tests = MagicMock(
        return_value=TestExecutionReport(
            sandbox_available=True,
            sandbox_status="passed",
            sandbox_message="All 1/1 sandboxed tests passed.",
            total_tests=1,
            passed_count=1,
            failed_count=0,
        )
    )

    orchestrator = OrchestratorAgent(settings=settings, llm_service=llm_service, sandbox_service=sandbox)
    state = orchestrator.run_workflow("def safe_div(a, b):\n    return a / b\n", run_tests=True)

    assert state["analysis_mode"] == "hybrid_ai"
    sources = {b["source"] for b in state["detected_bugs"]}
    assert "static_analysis" in sources
    assert "ai_model" in sources
    assert state["final_status"] == "resolved"
    assert state["verification"]["tests_passed"] is True
    assert state["verification"]["logically_verified"] is True


def test_validation_retries_when_residual_high_bug_or_test_fails():
    """Validation triggers retry (max 3 attempts) if residual high bug remains or tests fail."""
    settings = Settings(LLM_PROVIDER="none", LLM_API_KEY="", MAX_FIX_ATTEMPTS=3)
    sandbox = DockerSandboxService(settings)
    sandbox.execute_tests = MagicMock(
        return_value=TestExecutionReport(
            sandbox_available=True,
            sandbox_status="failed",
            sandbox_message="1 failed",
            total_tests=2,
            passed_count=1,
            failed_count=1,
            stderr="IndexError: list index out of range",
        )
    )

    orchestrator = OrchestratorAgent(settings=settings, sandbox_service=sandbox)
    state = orchestrator.run_workflow("def f(x):\n    return x\n", run_tests=True)

    assert state["attempt"] == 3
    assert sandbox.execute_tests.call_count == 3
    assert state["final_status"] == "needs_review"
    assert state["verification"]["tests_passed"] is False
