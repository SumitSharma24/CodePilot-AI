"""Debugging session history retrieval and deletion endpoints."""

import logging

from fastapi import APIRouter, Depends
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.core.exceptions import CodePilotError, ResourceNotFoundError
from app.database.models import DebuggingSession
from app.database.session import get_db
from app.schemas.session import (
    DeleteSessionResponse,
    SessionDetail,
    SessionListResponse,
    SessionSummary,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/sessions", tags=["Sessions"])


@router.get("", response_model=SessionListResponse, summary="Retrieve debugging history and dashboard metrics")
def list_sessions(limit: int = 50, db: Session = Depends(get_db)):
    safe_limit = max(1, min(limit, 200))
    rows = (
        db.query(DebuggingSession)
        .order_by(desc(DebuggingSession.created_at), desc(DebuggingSession.id))
        .limit(safe_limit)
        .all()
    )

    all_rows = db.query(DebuggingSession).all()
    total_sessions = len(all_rows)
    total_bugs = sum(len(r.detected_bugs or []) for r in all_rows)
    successful_corrections = sum(1 for r in all_rows if r.status in ("resolved", "fixed_untested"))

    total_tests_run = sum((r.test_results or {}).get("total_tests", 0) for r in all_rows)
    total_tests_passed = sum((r.test_results or {}).get("passed_count", 0) for r in all_rows)
    test_success_rate = round((total_tests_passed / total_tests_run) * 100, 1) if total_tests_run > 0 else 0.0

    summaries = []
    for row in rows:
        tests = row.test_results or {}
        expl = row.explanations or {}
        preview_lines = [line.strip() for line in (row.original_code or "").splitlines() if line.strip()]
        preview = preview_lines[0][:90] if preview_lines else "(empty)"
        summaries.append(
            SessionSummary(
                session_id=row.session_id,
                status=row.status,
                bug_count=len(row.detected_bugs or []),
                tests_total=int(tests.get("total_tests", 0)),
                tests_passed=int(tests.get("passed_count", 0)),
                analysis_mode=str(expl.get("analysis_mode", "static_fallback")),
                code_preview=preview,
                created_at=row.created_at.isoformat(),
            )
        )

    return SessionListResponse(
        sessions=summaries,
        total_sessions=total_sessions,
        total_bugs_detected=total_bugs,
        successful_corrections=successful_corrections,
        test_success_rate=test_success_rate,
    )


@router.get("/{session_id}", response_model=SessionDetail, summary="Retrieve a specific debugging session")
def get_session(session_id: str, db: Session = Depends(get_db)):
    row = db.query(DebuggingSession).filter(DebuggingSession.session_id == session_id).first()
    if not row:
        raise ResourceNotFoundError(f"Debugging session '{session_id}' was not found.")

    return SessionDetail(
        id=row.id,
        session_id=row.session_id,
        original_code=row.original_code,
        corrected_code=row.corrected_code,
        detected_bugs=row.detected_bugs or [],
        explanations=row.explanations or {},
        test_results=row.test_results or {},
        optimization_report=row.optimization_report or {},
        status=row.status,
        created_at=row.created_at.isoformat(),
    )


@router.delete("/{session_id}", response_model=DeleteSessionResponse, summary="Delete a debugging session")
def delete_session(session_id: str, db: Session = Depends(get_db)):
    row = db.query(DebuggingSession).filter(DebuggingSession.session_id == session_id).first()
    if not row:
        raise ResourceNotFoundError(f"Debugging session '{session_id}' was not found.")

    try:
        db.delete(row)
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.error("Failed to delete session %s: %s", session_id, type(exc).__name__)
        raise CodePilotError("Failed to delete debugging session.", status_code=500, error_code="DB_ERROR") from exc

    return DeleteSessionResponse(
        session_id=session_id,
        deleted=True,
        message="Debugging session deleted successfully.",
    )
