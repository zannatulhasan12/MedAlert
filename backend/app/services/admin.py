"""What the Super Admin may do: turn accounts and pharmacies off or on."""

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Pharmacy, User, UserProfile, UserSession
from app.schemas.pharmacy import PharmacyOut, PharmacyPage, UserPage, UserRow
from app.services import audit


def user_row(user: User, full_name: str) -> UserRow:
    return UserRow(
        id=user.id,
        email=user.email,
        full_name=full_name,
        email_confirmed=user.email_verified_at is not None,
        is_active=user.is_active,
        is_super_admin=user.is_super_admin,
    )


def list_users(db: Session, page: int, page_size: int) -> UserPage:
    rows = db.execute(
        select(User, UserProfile.full_name)
        .join(UserProfile, UserProfile.user_id == User.id)
        .order_by(User.id)
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    total = db.scalar(select(func.count()).select_from(User)) or 0
    return UserPage(items=[user_row(user, name) for user, name in rows.all()], total=total)


def set_user_active(db: Session, admin: User, user_id: int, is_active: bool) -> UserRow:
    if user_id == admin.id:
        raise AppError(409, "own_account", "You cannot turn off your own account.")
    user = db.get(User, user_id)
    if user is None:
        raise AppError(404, "not_found", "Not found.")
    user.is_active = is_active
    if not is_active:
        db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    action = "user.turned_on" if is_active else "user.turned_off"
    audit.record(db, action, "users", user.id, user_id=admin.id)
    db.commit()
    return user_row(user, user.profile.full_name)


def list_pharmacies(db: Session, page: int, page_size: int) -> PharmacyPage:
    rows = db.scalars(select(Pharmacy).order_by(Pharmacy.id).limit(page_size).offset((page - 1) * page_size))
    total = db.scalar(select(func.count()).select_from(Pharmacy)) or 0
    return PharmacyPage(items=[PharmacyOut.model_validate(row) for row in rows], total=total)


def set_pharmacy_status(db: Session, admin: User, pharmacy_id: int, status: str) -> PharmacyOut:
    pharmacy = db.get(Pharmacy, pharmacy_id)
    if pharmacy is None:
        raise AppError(404, "not_found", "Not found.")
    pharmacy.status = status
    audit.record(
        db,
        f"pharmacy.{status}",
        "pharmacies",
        pharmacy.id,
        user_id=admin.id,
        pharmacy_id=pharmacy.id,
    )
    db.commit()
    return PharmacyOut.model_validate(pharmacy)


def make_super_admin(db: Session, user: User) -> None:
    """Only the command in app/make_super_admin.py calls this, never the website."""
    if user.email_verified_at is None or not user.is_active:
        raise AppError(409, "not_ready", "This account must be confirmed and turned on first.")
    user.is_super_admin = True
    audit.record(db, "user.made_super_admin", "users", user.id, user_id=None)
    db.commit()
