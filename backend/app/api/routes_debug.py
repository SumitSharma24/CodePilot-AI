"""Debugging, static analysis, and sandbox test execution endpoints."""

import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.agents.orchestrator import OrchestratorAgent
from app.core.config import get_settings
from app.core.exceptions import CodePilotError, ValidationError
from app.database.models import DebuggingSession
from app.database.session import get_db
from app.schemas.debug import (
    AnalyzeRequest,
    AnalyzeResponse,
    DebugRequest,
    DebugResponse,
    ExplanationBundle,
    OptimizationReport,
    RunTestsRequest,
    TestExecutionReport,
    VerificationBreakdown,
)
from app.services.docker_sandbox import DockerSandboxService
from app.services.static_analyzer import run_static_analysis
from app.services.test_generator import generate_deterministic_tests
from app.utils.code_utils import compute_unified_diff, validate_code_size

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["Debugging"])


def _validate_size_or_raise(code: str) -> None:
    settings = get_settings()
    ok, byte_len = validate_code_size(code, settings.SANDBOX_MAX_CODE_BYTES)
    if not ok:
        raise ValidationError(
            f"Submitted source code ({byte_len} bytes) exceeds maximum allowed limit "
            f"({settings.SANDBOX_MAX_CODE_BYTES} bytes)."
        )


@router.post("/analyze", response_model=AnalyzeResponse, summary="Perform deterministic static code analysis")
def analyze_code(payload: AnalyzeRequest):
    _validate_size_or_raise(payload.code)
    result = run_static_analysis(payload.code)
    return AnalyzeResponse(
        syntax_valid=result.syntax_valid,
        bugs=result.bugs,
        pylint_warnings=result.pylint_warnings,
        metrics=result.metrics,
    )


@router.post("/test", response_model=TestExecutionReport, summary="Run tests inside isolated Docker sandbox")
def run_sandbox_tests(payload: RunTestsRequest):
    _validate_size_or_raise(payload.code)
    settings = get_settings()
    sandbox = DockerSandboxService(settings)

    test_code = payload.test_code
    if not test_code or not test_code.strip():
        test_code = generate_deterministic_tests(payload.code)
    else:
        _validate_size_or_raise(test_code)
        try:
            compile(test_code, "<custom_tests>", "exec")
        except SyntaxError as exc:
            raise ValidationError(f"Provided test code contains a syntax error at line {exc.lineno}: {exc.msg}") from exc

    return sandbox.execute_tests(payload.code, test_code)


@router.post("/debug", response_model=DebugResponse, summary="Execute the 6-agent LangGraph debugging workflow")
def debug_code(payload: DebugRequest, db: Session = Depends(get_db)):
    _validate_size_or_raise(payload.code)
    settings = get_settings()
    session_id = str(uuid.uuid4())

    orchestrator = OrchestratorAgent(settings=settings)
    final_state = orchestrator.run_workflow(
        code=payload.code,
        beginner_mode=payload.beginner_mode,
        run_tests=payload.run_tests,
        filename=payload.filename or "submission.py",
        session_id=session_id,
    )

    corrected_code = final_state.get("corrected_code", payload.code)
    unified_diff = compute_unified_diff(
        payload.code,
        corrected_code,
        filename=payload.filename or "submission.py",
    )

    explanations_dict = dict(final_state.get("explanations", {}))
    explanations_bundle = ExplanationBundle.model_validate(explanations_dict)
    test_report = TestExecutionReport.model_validate(final_state.get("test_results", {}))
    opt_report = OptimizationReport.model_validate(final_state.get("optimization_report", {}))
    verification = VerificationBreakdown.model_validate(final_state.get("verification", {}))
    agent_trace = final_state.get("agent_trace", [])
    attempts_used = int(final_state.get("attempt", 1))
    max_attempts = int(final_state.get("max_attempts", settings.MAX_FIX_ATTEMPTS))
    final_status = str(final_state.get("final_status", "completed"))

    # Persist workflow metadata inside explanations JSON for clean restoration on history reopen
    persisted_explanations = explanations_bundle.model_dump()
    persisted_explanations["verification"] = verification.model_dump()
    persisted_explanations["agent_trace"] = agent_trace
    persisted_explanations["attempts_used"] = attempts_used
    persisted_explanations["max_attempts"] = max_attempts
    persisted_explanations["unified_diff"] = unified_diff
    persisted_explanations["beginner_mode"] = payload.beginner_mode

    created_at = datetime.now(timezone.utc)
    try:
        record = DebuggingSession(
            session_id=session_id,
            original_code=payload.code,
            corrected_code=corrected_code,
            detected_bugs=final_state.get("detected_bugs", []),
            explanations=persisted_explanations,
            test_results=test_report.model_dump(),
            optimization_report=opt_report.model_dump(),
            status=final_status,
            created_at=created_at,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
    except Exception as exc:
        db.rollback()
        logger.error("Failed to save debugging session: %s", type(exc).__name__)
        raise CodePilotError("Failed to persist debugging session to database.", status_code=500, error_code="DB_ERROR") from exc

    return DebugResponse(
        session_id=session_id,
        status=final_status,
        original_code=payload.code,
        corrected_code=corrected_code,
        unified_diff=unified_diff,
        detected_bugs=final_state.get("detected_bugs", []),
        explanations=explanations_bundle,
        test_results=test_report,
        optimization_report=opt_report,
        verification=verification,
        attempts_used=attempts_used,
        max_attempts=max_attempts,
        agent_trace=agent_trace,
        created_at=created_at.isoformat(),
    )
