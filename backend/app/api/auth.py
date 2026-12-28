"""Addresses for registering, logging in and resetting a password."""

from fastapi import APIRouter, Response

from app.api.deps import SESSION_COOKIE, Db, SessionToken
from app.schemas.account import ForgotPasswordIn, LoginIn, Message, RegisterIn, ResetPasswordIn, TokenIn
from app.services import accounts

router = APIRouter(prefix="/api/auth", tags=["Accounts"])

# secure: only over HTTPS (browsers also allow it on your own PC).
# httponly: page scripts cannot read it. samesite: other websites cannot use it to change data.
COOKIE = {"key": SESSION_COOKIE, "path": "/", "secure": True, "httponly": True, "samesite": "lax"}


@router.post("/register", status_code=202)
def register(form: RegisterIn, db: Db) -> Message:
    accounts.register(db, form)
    return Message(message="Please check your email to finish.")


@router.post("/verify-email")
def verify_email(form: TokenIn, db: Db) -> Message:
    accounts.verify_email(db, form.token)
    return Message(message="Your email is confirmed. You can log in now.")


@router.post("/login")
def login(form: LoginIn, db: Db, response: Response) -> Message:
    token = accounts.login(db, form)
    response.set_cookie(value=token, max_age=int(accounts.SESSION_LASTS.total_seconds()), **COOKIE)
    return Message(message="You are logged in.")


@router.post("/logout")
def logout(db: Db, response: Response, token: SessionToken = None) -> Message:
    if token:
        accounts.logout(db, token)
    response.delete_cookie(**COOKIE)
    return Message(message="You are logged out.")


@router.post("/forgot-password", status_code=202)
def forgot_password(form: ForgotPasswordIn, db: Db) -> Message:
    accounts.forgot_password(db, form.email)
    return Message(message="If this email has an account, we sent a link to it.")


@router.post("/reset-password")
def reset_password(form: ResetPasswordIn, db: Db) -> Message:
    accounts.reset_password(db, form.token, form.password)
    return Message(message="Your password is changed. Please log in.")
