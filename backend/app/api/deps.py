"""Small checks that many addresses share."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Cookie, Depends, Path
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError
from app.models import User
from app.services import access, accounts

SESSION_COOKIE = "medalert_session"

Db = Annotated[Session, Depends(get_db)]
SessionToken = Annotated[str | None, Cookie(alias=SESSION_COOKIE, include_in_schema=False)]


def current_user(db: Db, token: SessionToken = None) -> User:
    """Answers "who are you?". Any address that uses CurrentUser needs a login."""
    user = accounts.user_from_session(db, token) if token else None
    if user is None:
        raise AppError(401, "not_logged_in", "Please log in.")
    return user


CurrentUser = Annotated[User, Depends(current_user)]
RecordId = Annotated[int, Path(ge=1, le=2**63 - 1)]


def pharmacy_access(pharmacy_id: RecordId, user: CurrentUser, db: Db) -> access.Access:
    """Answers "do they work here?". People from other pharmacies get "not found"."""
    return access.get_access(db, user, pharmacy_id)


PharmacyAccess = Annotated[access.Access, Depends(pharmacy_access)]


def needs(permission: str) -> Callable[[access.Access], access.Access]:
    """Use as Depends(needs("staff.manage")) on an address that needs that permission."""

    def check(found: PharmacyAccess) -> access.Access:
        if permission not in found.permissions:
            raise AppError(403, "not_allowed", "You are not allowed to do this.")
        return found

    return check


def super_admin(user: CurrentUser) -> User:
    if not user.is_super_admin:
        raise AppError(403, "not_allowed", "You are not allowed to do this.")
    return user


SuperAdmin = Annotated[User, Depends(super_admin)]
