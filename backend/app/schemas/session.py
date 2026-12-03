"""Pydantic schemas for debugging session history endpoints."""

from typing import Any, Dict, List
from pydantic import BaseModel


class SessionSummary(BaseModel):
    """Compact representation of a stored debugging session."""

    session_id: str
    status: str
    bug_count: int
    tests_total: int
    tests_passed: int
    analysis_mode: str
    code_preview: str
    created_at: str


class SessionDetail(BaseModel):
    """Full stored debugging session payload."""

    id: int
    session_id: str
    original_code: str
    corrected_code: str
    detected_bugs: List[Dict[str, Any]]
    explanations: Dict[str, Any]
    test_results: Dict[str, Any]
    optimization_report: Dict[str, Any]
    status: str
    created_at: str


class SessionListResponse(BaseModel):
    """Paginated/summarized list of sessions plus dashboard metrics."""

    sessions: List[SessionSummary]
    total_sessions: int
    total_bugs_detected: int
    successful_corrections: int
    test_success_rate: float


class DeleteSessionResponse(BaseModel):
    """Response confirming deletion of a session."""

    session_id: str
    deleted: bool
    message: str
