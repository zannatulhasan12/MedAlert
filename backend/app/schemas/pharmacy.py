"""What the website may send about pharmacies and staff, and what it gets back."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.account import NO_CONTROL_CHARACTERS, Email, Name, Phone

RoleCode = Literal["owner", "pharmacist", "inventory_manager", "cashier"]
RecordId = Annotated[int, Field(ge=1, le=2**63 - 1)]
ShortText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=300, pattern=NO_CONTROL_CHARACTERS),
]


class PharmacyIn(BaseModel):
    name: Name
    registration_number: Name | None = None
    phone: Phone | None = None
    email: Email | None = None
    address: ShortText | None = None


class PharmacyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    registration_number: str | None
    phone: str | None
    email: str | None
    address: str | None
    status: str


class BranchIn(BaseModel):
    name: Name
    phone: Phone | None = None
    address: ShortText | None = None


class BranchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    phone: str | None
    address: str | None
    is_active: bool


class MemberIn(BaseModel):
    email: Email
    role: RoleCode
    branch_ids: Annotated[list[RecordId], Field(max_length=100)] = []
    # Only the "Ask" codes of design Part 7, such as sales.discount for a cashier.
    extra_permissions: Annotated[list[str], Field(max_length=20)] = []


# A box can be left out, and then it is not changed.
class MemberChange(BaseModel):
    role: RoleCode = Field(default=None)
    branch_ids: Annotated[list[RecordId], Field(max_length=100)] = Field(default=None)
    extra_permissions: Annotated[list[str], Field(max_length=20)] = Field(default=None)
    status: Literal["removed"] = Field(default=None)


class MemberOut(BaseModel):
    id: int
    email: str
    full_name: str | None  # Empty until the person accepts.
    role: str
    status: str
    branch_ids: list[int]
    extra_permissions: list[str]


class MyPharmacyOut(BaseModel):
    pharmacy_id: int
    name: str
    pharmacy_status: str
    role: str
    status: str
    permissions: list[str]


class UserRow(BaseModel):
    id: int
    email: str
    full_name: str
    email_confirmed: bool
    is_active: bool
    is_super_admin: bool


class UserPage(BaseModel):
    items: list[UserRow]
    total: int


class UserChange(BaseModel):
    is_active: bool


class PharmacyPage(BaseModel):
    items: list[PharmacyOut]
    total: int


class PharmacyChange(BaseModel):
    status: Literal["active", "suspended"]
