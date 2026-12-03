"""Pydantic schemas for debugging, analysis, and testing endpoints."""

from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


SeverityLevel = Literal["critical", "high", "medium", "low", "info"]
BugSource = Literal["static_analysis", "ai_model", "runtime_test"]


class BugFinding(BaseModel):
    """Structured representation of a detected Python bug or code issue."""

    title: str = Field(..., min_length=1, max_length=200)
    category: str = Field(..., min_length=1, max_length=80)
    line_number: Optional[int] = Field(default=None, ge=1)
    severity: SeverityLevel = "medium"
    description: str = Field(..., min_length=1)
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    suggested_resolution: str = Field(..., min_length=1)
    source: BugSource = "static_analysis"


class BugExplanation(BaseModel):
    """Detailed explanation for a detected bug in both standard and beginner modes."""

    bug_title: str
    standard_explanation: str
    beginner_explanation: str
    small_example: str = ""
    why_original_failed: str = ""
    why_fix_works: str = ""


class ExplanationBundle(BaseModel):
    """Aggregated explanations and workflow metadata."""

    summary: str
    beginner_summary: str
    intended_behavior: str = ""
    logic_analysis: str = ""
    edge_cases_identified: List[str] = Field(default_factory=list)
    bug_explanations: List[BugExplanation] = Field(default_factory=list)
    fix_changes_summary: List[str] = Field(default_factory=list)
    analysis_mode: Literal["hybrid_ai", "static_fallback"] = "static_fallback"
    llm_status: str = "LLM API key not configured; running deterministic static analysis fallback."


class TestCaseResult(BaseModel):
    """Individual automated test case outcome."""

    name: str
    category: Literal["normal", "boundary", "edge_case", "regression"] = "normal"
    status: Literal["passed", "failed", "error", "skipped"] = "passed"
    duration_ms: float = 0.0
    message: str = ""


class TestExecutionReport(BaseModel):
    """Structured result from sandboxed pytest execution."""

    sandbox_available: bool = False
    sandbox_mode: Optional[str] = None
    sandbox_status: Literal["passed", "failed", "timeout", "error", "unavailable", "skipped"] = "unavailable"
    sandbox_message: str = ""
    total_tests: int = 0
    passed_count: int = 0
    failed_count: int = 0
    error_count: int = 0
    test_cases: List[TestCaseResult] = Field(default_factory=list)
    generated_test_code: str = ""
    stdout: str = ""
    stderr: str = ""
    execution_time_ms: float = 0.0


class OptimizationSuggestion(BaseModel):
    """Single optimization or readability recommendation."""

    title: str
    category: Literal["performance", "readability", "complexity", "best_practice"] = "best_practice"
    line_number: Optional[int] = None
    explanation: str
    recommendation: str
    complexity_note: Optional[str] = None


class OptimizationReport(BaseModel):
    """Structured code optimization and quality report."""

    suggestions: List[OptimizationSuggestion] = Field(default_factory=list)
    overall_quality_note: str = ""


class VerificationBreakdown(BaseModel):
    """Distinguishes syntax, execution, test, and logical verification levels."""

    syntax_valid: bool = False
    execution_succeeded: bool = False
    tests_passed: bool = False
    logically_verified: bool = False
    verification_note: str = (
        "Passing automated test cases improves confidence in observed inputs but does not prove "
        "all possible bugs have been eliminated."
    )


class AgentTraceStep(BaseModel):
    """Trace entry recording a single LangGraph agent execution step."""

    attempt: int = 1
    agent_name: str
    status: str
    summary: str


class DebugRequest(BaseModel):
    """Request payload for POST /api/debug."""

    code: str = Field(..., description="Python source code to analyze, fix, and test.")
    beginner_mode: bool = Field(default=False, description="Enable 'Explain Like I'm a Beginner' mode.")
    run_tests: bool = Field(default=True, description="Run generated tests in the isolated Docker sandbox.")
    filename: Optional[str] = Field(default="submission.py", max_length=120)

    @field_validator("code")
    @classmethod
    def validate_non_empty_code(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Source code cannot be empty or whitespace only.")
        return value


class AnalyzeRequest(BaseModel):
    """Request payload for POST /api/analyze."""

    code: str = Field(..., description="Python source code to statically analyze.")

    @field_validator("code")
    @classmethod
    def validate_non_empty_code(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Source code cannot be empty or whitespace only.")
        return value


class AnalyzeResponse(BaseModel):
    """Response payload for POST /api/analyze."""

    syntax_valid: bool
    bugs: List[BugFinding]
    pylint_warnings: List[str] = Field(default_factory=list)
    metrics: dict = Field(default_factory=dict)


class RunTestsRequest(BaseModel):
    """Request payload for POST /api/test."""

    code: str = Field(..., description="Python source code to test in the sandbox.")
    test_code: Optional[str] = Field(default=None, description="Optional custom pytest test suite.")

    @field_validator("code")
    @classmethod
    def validate_non_empty_code(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Source code cannot be empty or whitespace only.")
        return value


class DebugResponse(BaseModel):
    """Full structured debugging report returned by POST /api/debug."""

    session_id: str
    status: str
    original_code: str
    corrected_code: str
    unified_diff: str = ""
    detected_bugs: List[BugFinding]
    explanations: ExplanationBundle
    test_results: TestExecutionReport
    optimization_report: OptimizationReport
    verification: VerificationBreakdown
    attempts_used: int
    max_attempts: int
    agent_trace: List[AgentTraceStep] = Field(default_factory=list)
    created_at: str
