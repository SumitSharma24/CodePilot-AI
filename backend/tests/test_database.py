"""Tests for SQLite SQLAlchemy persistence and PostgreSQL configuration helpers."""

from unittest.mock import patch

from app.core.config import Settings
from app.database.models import DebuggingSession
from app.database.session import build_engine, normalize_database_url


def test_database_session_creation_and_retrieval(test_db_session):
    record = DebuggingSession(
        session_id="sess-12345",
        original_code="def f(): return 1/0",
        corrected_code="def f(): return 0",
        detected_bugs=[{"title": "Direct Division by Zero", "severity": "critical"}],
        explanations={"summary": "Fixed division by zero."},
        test_results={"sandbox_status": "unavailable", "total_tests": 0, "passed_count": 0},
        optimization_report={"suggestions": []},
        status="fixed_untested",
    )
    test_db_session.add(record)
    test_db_session.commit()

    loaded = test_db_session.query(DebuggingSession).filter_by(session_id="sess-12345").first()
    assert loaded is not None
    assert loaded.original_code == "def f(): return 1/0"
    assert loaded.corrected_code == "def f(): return 0"
    assert loaded.detected_bugs[0]["title"] == "Direct Division by Zero"
    assert loaded.status == "fixed_untested"
    assert loaded.created_at is not None


def test_normalize_database_url_postgres_scheme():
    assert (
        normalize_database_url("postgres://user:pass@host:5432/dbname")
        == "postgresql://user:pass@host:5432/dbname"
    )
    assert (
        normalize_database_url("postgresql://user:pass@host:5432/dbname")
        == "postgresql://user:pass@host:5432/dbname"
    )
    assert normalize_database_url("sqlite:///./codepilot.db") == "sqlite:///./codepilot.db"


def test_build_engine_postgresql_and_sqlite_configs():
    with patch("app.database.session.create_engine") as mock_create:
        build_engine("postgres://user:pass@db.internal:5432/codepilot")
        mock_create.assert_called_once_with(
            "postgresql://user:pass@db.internal:5432/codepilot",
            connect_args={},
            pool_pre_ping=True,
        )

    with patch("app.database.session.create_engine") as mock_create_sqlite:
        build_engine("sqlite:///./local_test.db")
        mock_create_sqlite.assert_called_once_with(
            "sqlite:///./local_test.db",
            connect_args={"check_same_thread": False},
            pool_pre_ping=True,
        )


def test_build_engine_real_postgresql_dialect_imports_psycopg():
    """Verify SQLAlchemy 2.1 postgresql:// dialect resolves installed psycopg driver without connecting."""
    pg_engine = build_engine("postgres://user:pass@localhost:5432/codepilot")
    assert pg_engine.dialect.name == "postgresql"
    pg_engine.dispose()


def test_cors_and_port_configuration_parsing():
    settings = Settings(
        PORT=10000,
        CORS_ORIGINS="https://codepilot.onrender.com/, http://localhost:5173",
    )
    assert settings.PORT == 10000
    assert settings.cors_origins_list == [
        "https://codepilot.onrender.com",
        "http://localhost:5173",
    ]
