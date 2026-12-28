"""Answers "are you allowed?" for a pharmacy (design Part 7)."""

from dataclasses import dataclass

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import MemberPermission, Permission, Pharmacy, PharmacyMember, Role, RolePermission, User


@dataclass
class Access:
    """One person at one pharmacy, and what they may do there."""

    user: User
    pharmacy: Pharmacy
    member: PharmacyMember
    role: str
    permissions: set[str]


def permissions_of(db: Session, member: PharmacyMember) -> set[str]:
    """What the role gives, plus what the owner turned on for this person."""
    granted = select(MemberPermission.permission_id).where(MemberPermission.member_id == member.id)
    return set(
        db.scalars(
            select(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(
                RolePermission.role_id == member.role_id,
                or_(RolePermission.needs_owner_ok.is_(False), Permission.id.in_(granted)),
            )
        )
    )


def get_access(db: Session, user: User, pharmacy_id: int) -> Access:
    row = db.execute(
        select(PharmacyMember, Pharmacy, Role.code)
        .join(Pharmacy, Pharmacy.id == PharmacyMember.pharmacy_id)
        .join(Role, Role.id == PharmacyMember.role_id)
        .where(
            PharmacyMember.user_id == user.id,
            PharmacyMember.pharmacy_id == pharmacy_id,
            PharmacyMember.status == "active",
        )
    ).one_or_none()
    if row is None:  # The same answer whether the pharmacy exists or not.
        raise AppError(404, "not_found", "Not found.")
    member, pharmacy, role = row
    if pharmacy.status != "active":
        raise AppError(403, "pharmacy_off", "This pharmacy account is turned off.")
    return Access(user, pharmacy, member, role, permissions_of(db, member))
