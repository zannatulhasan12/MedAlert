"""Every table is imported here, so Alembic can see them all."""

from app.models.base import Base
from app.models.pharmacy import (
    MemberBranch,
    MemberPermission,
    Permission,
    Pharmacy,
    PharmacyBranch,
    PharmacyMember,
    Role,
    RolePermission,
)
from app.models.record import AuditLog, UploadedDocument
from app.models.user import User, UserProfile, UserSession, UserSettings, UserToken

__all__ = [
    "AuditLog",
    "Base",
    "MemberBranch",
    "MemberPermission",
    "Permission",
    "Pharmacy",
    "PharmacyBranch",
    "PharmacyMember",
    "Role",
    "RolePermission",
    "UploadedDocument",
    "User",
    "UserProfile",
    "UserSession",
    "UserSettings",
    "UserToken",
]
