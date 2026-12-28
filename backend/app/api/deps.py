"""Small checks that many addresses share."""

from typing import Annotated

from fastapi import Cookie, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError
from app.models import User
from app.services import accounts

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
