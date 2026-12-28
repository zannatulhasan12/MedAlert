"""What the website may send about accounts, and what it gets back."""

from typing import Annotated
from zoneinfo import available_timezones

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

NO_CONTROL_CHARACTERS = r"^[^\x00-\x1f\x7f]*$"


def known_timezone(value: str) -> str:
    if value not in available_timezones():
        raise ValueError("This time zone is not known")
    return value


Email = Annotated[EmailStr, AfterValidator(str.lower)]
Password = Annotated[str, Field(min_length=12, max_length=128)]
FullName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100, pattern=NO_CONTROL_CHARACTERS),
]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9][0-9 ()-]{5,19}$")]
NoticeDay = Annotated[int, Field(ge=1, le=365)]


class Message(BaseModel):
    message: str


class RegisterIn(BaseModel):
    email: Email
    password: Password
    full_name: FullName


class LoginIn(BaseModel):
    email: Email
    password: Annotated[str, Field(max_length=128)]


class TokenIn(BaseModel):
    token: Annotated[str, Field(max_length=200)]


class ForgotPasswordIn(BaseModel):
    email: Email


class ResetPasswordIn(TokenIn):
    password: Password


class ProfileOut(BaseModel):
    id: int
    email: str
    full_name: str
    phone: str | None
    is_super_admin: bool


# In the two PATCH forms a box can be left out, and then it is not changed.
class ProfileIn(BaseModel):
    full_name: FullName = Field(default=None)
    phone: Phone | None = None


class SettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    timezone: str
    expiry_notice_days: list[int]
    expiry_notices_on: bool
    reminder_notices_on: bool


class SettingsIn(BaseModel):
    timezone: Annotated[str, AfterValidator(known_timezone)] = Field(default=None)
    expiry_notice_days: Annotated[list[NoticeDay], Field(max_length=10)] = Field(default=None)
    expiry_notices_on: bool = Field(default=None)
    reminder_notices_on: bool = Field(default=None)
