"""SQLAlchemy ORM model for debugging sessions."""

from datetime import datetime, timezone
from sqlalchemy import JSON, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.database.session import Base


class DebuggingSession(Base):
    """Persists each CodePilot AI debugging workflow execution."""

    __tablename__ = "debugging_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    original_code: Mapped[str] = mapped_column(Text, nullable=False)
    corrected_code: Mapped[str] = mapped_column(Text, nullable=False, default="")
    detected_bugs: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    explanations: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    test_results: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    optimization_report: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
