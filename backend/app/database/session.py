"""SQLAlchemy engine, session factory, and initialization helpers."""

from typing import Generator, Optional
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from app.core.config import get_settings


class Base(DeclarativeBase):
    """Base declarative class for SQLAlchemy ORM models."""


def normalize_database_url(database_url: str) -> str:
    """Normalize Render/Heroku-style postgres:// URLs to postgresql:// for SQLAlchemy 2.x."""
    cleaned = (database_url or "").strip()
    if cleaned.startswith("postgres://"):
        return "postgresql://" + cleaned[len("postgres://") :]
    return cleaned


def build_engine(database_url: Optional[str] = None):
    """Create a SQLAlchemy engine supporting both SQLite (local) and PostgreSQL (Render)."""
    raw_url = database_url if database_url is not None else get_settings().DATABASE_URL
    normalized_url = normalize_database_url(raw_url)
    connect_args = {}
    if normalized_url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    return create_engine(
        normalized_url,
        connect_args=connect_args,
        pool_pre_ping=True,
    )


engine = build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    """Create database tables if they do not yet exist."""
    from app.database import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
