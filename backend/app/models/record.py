"""Uploaded files, and the diary of who did what."""

from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, Id


class UploadedDocument(Base):
    __tablename__ = "uploaded_documents"
    __table_args__ = (
        CheckConstraint("kind IN ('photo', 'invoice', 'import')", name="kind"),
        CheckConstraint("size_bytes > 0", name="size_bytes"),
    )

    id: Mapped[Id]
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    pharmacy_id: Mapped[int | None] = mapped_column(ForeignKey("pharmacies.id"))
    kind: Mapped[str]
    file_path: Mapped[str] = mapped_column(unique=True)
    original_name: Mapped[str]
    content_type: Mapped[str]
    size_bytes: Mapped[int]
    created_at: Mapped[CreatedAt]


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("audit_logs_pharmacy", "pharmacy_id", "created_at"),)

    id: Mapped[Id]
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    pharmacy_id: Mapped[int | None] = mapped_column(ForeignKey("pharmacies.id"))
    action: Mapped[str]
    table_name: Mapped[str | None]
    record_id: Mapped[int | None]
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    request_id: Mapped[str | None]
    created_at: Mapped[CreatedAt]
