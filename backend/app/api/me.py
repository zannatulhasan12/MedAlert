"""Addresses for the logged-in person's own profile and settings."""

from fastapi import APIRouter

from app.api.deps import CurrentUser, Db
from app.models import User
from app.schemas.account import ProfileIn, ProfileOut, SettingsIn, SettingsOut

router = APIRouter(prefix="/api/me", tags=["My profile"])


def profile_of(user: User) -> ProfileOut:
    return ProfileOut(
        id=user.id,
        email=user.email,
        full_name=user.profile.full_name,
        phone=user.profile.phone,
        is_super_admin=user.is_super_admin,
    )


@router.get("")
def see_profile(user: CurrentUser) -> ProfileOut:
    return profile_of(user)


@router.patch("")
def change_profile(form: ProfileIn, user: CurrentUser, db: Db) -> ProfileOut:
    for name, value in form.model_dump(exclude_unset=True).items():
        setattr(user.profile, name, value)
    db.commit()
    return profile_of(user)


@router.get("/settings")
def see_settings(user: CurrentUser) -> SettingsOut:
    return SettingsOut.model_validate(user.settings)


@router.patch("/settings")
def change_settings(form: SettingsIn, user: CurrentUser, db: Db) -> SettingsOut:
    for name, value in form.model_dump(exclude_unset=True).items():
        setattr(user.settings, name, value)
    db.commit()
    return SettingsOut.model_validate(user.settings)
