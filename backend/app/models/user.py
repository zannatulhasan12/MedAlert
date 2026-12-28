"""Tables about people: accounts, logins, one-time links, profiles and settings."""

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, false, func, text, true
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, Id, UpdatedAt


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("failed_logins >= 0", name="failed_logins"),
        Index("users_email_unique", func.lower(text("email")), unique=True),
    )

    id: Mapped[Id]
    email: Mapped[str]
    password_hash: Mapped[str]
    email_verified_at: Mapped[datetime | None]
    is_super_admin: Mapped[bool] = mapped_column(server_default=false(), default=False)
    is_active: Mapped[bool] = mapped_column(server_default=true(), default=True)
    failed_logins: Mapped[int] = mapped_column(Integer, server_default="0", default=0)
    locked_until: Mapped[datetime | None]
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[UpdatedAt]

    profile: Mapped["UserProfile"] = relationship()
    settings: Mapped["UserSettings"] = relationship()


class UserSession(Base):
    """One row per logged-in browser. Only a hash of the login token is stored."""

    __tablename__ = "user_sessions"

    id: Mapped[Id]
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    token_hash: Mapped[str] = mapped_column(unique=True)
    created_at: Mapped[CreatedAt]
    last_used_at: Mapped[CreatedAt]
    expires_at: Mapped[datetime]

    user: Mapped[User] = relationship()

    __table_args__ = (Index("user_sessions_user", "user_id"),)


class UserToken(Base):
    """One-time links: confirm an email address, or set a new password."""

    __tablename__ = "user_tokens"

    id: Mapped[Id]
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    purpose: Mapped[str]
    token_hash: Mapped[str] = mapped_column(unique=True)
    created_at: Mapped[CreatedAt]
    expires_at: Mapped[datetime]
    used_at: Mapped[datetime | None]

    __table_args__ = (
        CheckConstraint("purpose IN ('verify_email', 'reset_password')", name="purpose"),
        Index("user_tokens_user", "user_id"),
    )


class UserProfile(Base):
    __tablename__ = "user_profiles"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    full_name: Mapped[str]
    phone: Mapped[str | None]
    photo_id: Mapped[int | None] = mapped_column(ForeignKey("uploaded_documents.id", ondelete="SET NULL"))
    updated_at: Mapped[UpdatedAt]


class UserSettings(Base):
    __tablename__ = "user_settings"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    timezone: Mapped[str] = mapped_column(server_default="Asia/Dhaka")
    expiry_notice_days: Mapped[list[int]] = mapped_column(ARRAY(Integer), server_default="{90,60,30,7}")
    expiry_notices_on: Mapped[bool] = mapped_column(server_default=true())
    reminder_notices_on: Mapped[bool] = mapped_column(server_default=true())
    updated_at: Mapped[UpdatedAt]
