"""Health check endpoints reporting backend, database, LLM, and Docker sandbox status."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.services.docker_sandbox import DockerSandboxService

router = APIRouter(tags=["Health"])


@router.get("/", summary="Backend root health check")
def root_health():
    settings = get_settings()
    return {
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "ok",
    }


@router.get("/api/health", summary="Detailed application health status")
def api_health(db: Session = Depends(get_db)):
    settings = get_settings()
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    sandbox_available, sandbox_message = DockerSandboxService(settings).check_availability()

    return {
        "status": "healthy" if db_ok else "degraded",
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "database": "connected" if db_ok else "error",
        "llm": {
            "configured": settings.has_llm_credentials,
            "provider": settings.LLM_PROVIDER,
            "model": settings.LLM_MODEL,
            "mode": "hybrid_ai" if settings.has_llm_credentials else "static_fallback",
        },
        "sandbox": {
            "available": sandbox_available,
            "image": settings.SANDBOX_IMAGE,
            "message": sandbox_message,
        },
    }
