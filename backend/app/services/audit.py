"""The diary of who did what. Rows are only added, never changed (design Part 9)."""

from contextvars import ContextVar
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog

# Set at the start of every request, so an audit row can be matched with the app log.
current_request_id: ContextVar[str | None] = ContextVar("current_request_id", default=None)


def record(
    db: Session,
    action: str,
    table_name: str,
    record_id: int,
    *,
    user_id: int | None,
    pharmacy_id: int | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    """Call this before db.commit(), so the action and its row are saved together."""
    db.add(
        AuditLog(
            user_id=user_id,
            pharmacy_id=pharmacy_id,
            action=action,
            table_name=table_name,
            record_id=record_id,
            details=details or {},
            request_id=current_request_id.get(),
        )
    )
