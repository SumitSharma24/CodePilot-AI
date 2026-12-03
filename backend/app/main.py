"""FastAPI application entry point for CodePilot AI."""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes_debug import router as debug_router
from app.api.routes_health import router as health_router
from app.api.routes_sessions import router as sessions_router
from app.core.config import get_settings
from app.core.exceptions import CodePilotError
from app.core.logging_config import configure_logging
from app.database.session import init_db

settings = get_settings()
configure_logging(settings.LOG_LEVEL)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize SQLite tables on application startup."""
    init_db()
    logger.info("%s v%s initialized.", settings.APP_NAME, settings.APP_VERSION)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="CodePilot AI API",
        description="Autonomous multi-agent Python debugging, static analysis, test generation, and optimization platform.",
        version=settings.APP_VERSION,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(CodePilotError)
    async def handle_codepilot_error(_: Request, exc: CodePilotError):
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.error_code, "detail": exc.message},
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError):
        messages = []
        for err in exc.errors():
            loc = ".".join(str(x) for x in err.get("loc", []))
            messages.append(f"{loc}: {err.get('msg', 'Invalid value')}")
        return JSONResponse(
            status_code=422,
            content={"error": "VALIDATION_ERROR", "detail": "; ".join(messages) or "Invalid request payload."},
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_: Request, exc: Exception):
        logger.error("Unhandled exception (%s)", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={"error": "INTERNAL_ERROR", "detail": "An unexpected internal error occurred."},
        )

    app.include_router(health_router)
    app.include_router(debug_router)
    app.include_router(sessions_router)
    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", settings.PORT))
    uvicorn.run("app.main:app", host="0.0.0.0", port=port)
