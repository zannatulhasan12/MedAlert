"""The rules for accounts: register, confirm, log in, log out, reset a password (design Part 6)."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import NO_ACCOUNT_HASH, hash_token, new_token, passwords
from app.models import User, UserProfile, UserSession, UserSettings, UserToken
from app.schemas.account import LoginIn, RegisterIn
from app.services import email

VERIFY_LINK_LASTS = timedelta(hours=24)
RESET_LINK_LASTS = timedelta(minutes=30)
SESSION_LASTS = timedelta(days=30)
SESSION_UNUSED_LASTS = timedelta(days=7)
MAX_WRONG_PASSWORDS = 5
LOCK_LASTS = timedelta(minutes=15)


def find_user(db: Session, address: str, *, lock: bool = False) -> User | None:
    query = select(User).where(func.lower(User.email) == address)
    # A locked row makes a second request for the same person wait for the first one.
    return db.scalar(query.with_for_update() if lock else query)


def register(db: Session, form: RegisterIn) -> None:
    """Never says if the email already has an account. Only its owner is told, by email."""
    password_hash = passwords.hash(form.password)
    user = find_user(db, form.email, lock=True)

    if user and user.email_verified_at:
        email.send_already_registered(user.email)
        return

    if user:  # Registered before, but never confirmed: start again with the new details.
        user.password_hash = password_hash
        user.profile.full_name = form.full_name
    else:
        user = User(email=form.email, password_hash=password_hash)
        user.profile = UserProfile(full_name=form.full_name)
        user.settings = UserSettings()
        db.add(user)
        try:
            db.flush()
        except IntegrityError:  # The same email was registered at the same moment.
            db.rollback()
            return

    token = make_link_token(db, user, "verify_email", VERIFY_LINK_LASTS)
    db.commit()
    email.send_verify_email(user.email, token)


def verify_email(db: Session, token: str) -> None:
    user = use_link_token(db, token, "verify_email")
    user.email_verified_at = datetime.now(UTC)
    db.commit()


def login(db: Session, form: LoginIn) -> str:
    """Checks the password and returns the secret token for the browser's cookie."""
    now = datetime.now(UTC)
    user = find_user(db, form.email, lock=True)
    password_ok = passwords.verify(form.password, user.password_hash if user else NO_ACCOUNT_HASH)

    is_locked = user is not None and user.locked_until is not None and user.locked_until > now
    if user is None or is_locked or not password_ok:
        if user and not is_locked:
            user.failed_logins += 1
            if user.failed_logins >= MAX_WRONG_PASSWORDS:
                user.failed_logins = 0
                user.locked_until = now + LOCK_LASTS
            db.commit()
        # One message for every case, so strangers cannot find out who has an account.
        raise AppError(
            401,
            "wrong_login",
            "Email or password is not correct. After 5 wrong tries, wait 15 minutes.",
        )

    if not user.email_verified_at:
        raise AppError(
            403, "email_not_confirmed", "Please confirm your email first. Register again for a new link."
        )
    if not user.is_active:
        raise AppError(403, "account_off", "This account is turned off.")

    user.failed_logins = 0
    user.locked_until = None
    db.execute(delete(UserSession).where(UserSession.user_id == user.id, UserSession.expires_at < now))
    token, token_hash = new_token()
    db.add(
        UserSession(user_id=user.id, token_hash=token_hash, last_used_at=now, expires_at=now + SESSION_LASTS)
    )
    db.commit()
    return token


def user_from_session(db: Session, token: str) -> User | None:
    now = datetime.now(UTC)
    session = db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(token)))
    if session is None or session.expires_at <= now or session.last_used_at <= now - SESSION_UNUSED_LASTS:
        return None
    if not session.user.is_active:
        return None
    if session.last_used_at < now - timedelta(minutes=5):  # Not on every click, to save work.
        session.last_used_at = now
        db.commit()
    return session.user


def logout(db: Session, token: str) -> None:
    db.execute(delete(UserSession).where(UserSession.token_hash == hash_token(token)))
    db.commit()


def forgot_password(db: Session, address: str) -> None:
    user = find_user(db, address, lock=True)
    if user is None or not user.is_active:
        return
    token = make_link_token(db, user, "reset_password", RESET_LINK_LASTS)
    db.commit()
    email.send_reset_password(user.email, token)


def reset_password(db: Session, token: str, password: str) -> None:
    user = use_link_token(db, token, "reset_password")
    user.password_hash = passwords.hash(password)
    user.failed_logins = 0
    user.locked_until = None
    # The link came by email, so this person owns the address.
    user.email_verified_at = user.email_verified_at or datetime.now(UTC)
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    db.commit()


def make_link_token(db: Session, user: User, purpose: str, lasts: timedelta) -> str:
    """Makes a one-time code. Older unused codes for the same purpose stop working."""
    db.execute(
        delete(UserToken).where(
            UserToken.user_id == user.id, UserToken.purpose == purpose, UserToken.used_at.is_(None)
        )
    )
    token, token_hash = new_token()
    db.add(
        UserToken(
            user_id=user.id, purpose=purpose, token_hash=token_hash, expires_at=datetime.now(UTC) + lasts
        )
    )
    return token


def use_link_token(db: Session, token: str, purpose: str) -> User:
    now = datetime.now(UTC)
    link = db.scalar(
        select(UserToken)
        .where(UserToken.token_hash == hash_token(token), UserToken.purpose == purpose)
        .with_for_update()
    )
    if link is None or link.used_at or link.expires_at <= now:
        raise AppError(
            409, "link_not_valid", "This link has expired or was already used. Please ask for a new one."
        )
    link.used_at = now
    return db.get_one(User, link.user_id)
