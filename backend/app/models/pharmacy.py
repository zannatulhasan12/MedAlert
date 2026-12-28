"""Tables about pharmacies: branches, staff, roles and permissions."""

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    false,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, Id, UpdatedAt


class Pharmacy(Base):
    __tablename__ = "pharmacies"
    __table_args__ = (CheckConstraint("status IN ('active', 'suspended', 'closed')", name="status"),)

    id: Mapped[Id]
    name: Mapped[str]
    registration_number: Mapped[str | None]
    phone: Mapped[str | None]
    email: Mapped[str | None]
    address: Mapped[str | None]
    currency: Mapped[str] = mapped_column(CHAR(3), server_default="BDT")
    status: Mapped[str] = mapped_column(server_default="active")
    is_sample: Mapped[bool] = mapped_column(server_default=false())
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[UpdatedAt]


class PharmacyBranch(Base):
    __tablename__ = "pharmacy_branches"
    __table_args__ = (UniqueConstraint("pharmacy_id", "name"), UniqueConstraint("id", "pharmacy_id"))

    id: Mapped[Id]
    pharmacy_id: Mapped[int] = mapped_column(ForeignKey("pharmacies.id"))
    name: Mapped[str]
    phone: Mapped[str | None]
    address: Mapped[str | None]
    is_active: Mapped[bool] = mapped_column(server_default=true())
    created_at: Mapped[CreatedAt]


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[Id]
    code: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]


class Permission(Base):
    __tablename__ = "permissions"

    id: Mapped[Id]
    code: Mapped[str] = mapped_column(unique=True)
    description: Mapped[str]


class RolePermission(Base):
    """needs_owner_ok = true means the owner must turn it on for that person."""

    __tablename__ = "role_permissions"

    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), primary_key=True)
    permission_id: Mapped[int] = mapped_column(ForeignKey("permissions.id"), primary_key=True)
    needs_owner_ok: Mapped[bool] = mapped_column(server_default=false())


class PharmacyMember(Base):
    __tablename__ = "pharmacy_members"
    __table_args__ = (
        CheckConstraint("status IN ('invited', 'active', 'removed')", name="status"),
        UniqueConstraint("pharmacy_id", "user_id"),
        UniqueConstraint("id", "pharmacy_id"),
        Index("pharmacy_members_user", "user_id"),
    )

    id: Mapped[Id]
    pharmacy_id: Mapped[int] = mapped_column(ForeignKey("pharmacies.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"))
    status: Mapped[str] = mapped_column(server_default="invited")
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[UpdatedAt]


class MemberBranch(Base):
    """Both links carry pharmacy_id, so a member can only get branches of their own pharmacy."""

    __tablename__ = "member_branches"
    __table_args__ = (
        ForeignKeyConstraint(
            ["member_id", "pharmacy_id"],
            ["pharmacy_members.id", "pharmacy_members.pharmacy_id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["branch_id", "pharmacy_id"], ["pharmacy_branches.id", "pharmacy_branches.pharmacy_id"]
        ),
    )

    member_id: Mapped[int] = mapped_column(primary_key=True)
    branch_id: Mapped[int] = mapped_column(primary_key=True)
    pharmacy_id: Mapped[int]


class MemberPermission(Base):
    __tablename__ = "member_permissions"

    member_id: Mapped[int] = mapped_column(
        ForeignKey("pharmacy_members.id", ondelete="CASCADE"), primary_key=True
    )
    permission_id: Mapped[int] = mapped_column(ForeignKey("permissions.id"), primary_key=True)
    granted_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    granted_at: Mapped[CreatedAt]
