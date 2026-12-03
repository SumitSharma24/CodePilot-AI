"""Shared LangGraph state schema for the multi-agent debugging workflow."""

from typing import Any, Dict, List, TypedDict


class DebuggingState(TypedDict):
    """Shared state passed across all six LangGraph agent nodes."""

    session_id: str
    filename: str
    original_code: str
    beginner_mode: bool
    run_tests: bool

    # Workflow control
    attempt: int
    max_attempts: int
    should_retry: bool
    retry_feedback: str
    final_status: str

    # Agent 2: Bug Detection outputs
    syntax_valid: bool
    detected_bugs: List[Dict[str, Any]]
    pylint_warnings: List[str]
    code_metrics: Dict[str, Any]

    # Agent 3: Code Analysis outputs
    explanations: Dict[str, Any]

    # Agent 4: Code Fixing outputs
    corrected_code: str
    fix_changes_summary: List[str]

    # Agent 5: Testing Agent outputs
    generated_test_code: str
    test_results: Dict[str, Any]

    # Agent 6: Validation Agent outputs
    verification: Dict[str, Any]
    validation_notes: str

    # Optimization & Observability
    optimization_report: Dict[str, Any]
    agent_trace: List[Dict[str, Any]]
    analysis_mode: str
    llm_status: str
