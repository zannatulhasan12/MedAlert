"""Addresses for registering a pharmacy and managing its branches and staff."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import CurrentUser, Db, PharmacyAccess, RecordId, needs
from app.schemas.pharmacy import (
    BranchIn,
    BranchOut,
    MemberChange,
    MemberIn,
    MemberOut,
    PharmacyIn,
    PharmacyOut,
)
from app.services import pharmacies
from app.services.access import Access

router = APIRouter(prefix="/api/pharmacies", tags=["Pharmacies and staff"])

StaffManager = Annotated[Access, Depends(needs("staff.manage"))]


@router.post("", status_code=201)
def register_pharmacy(form: PharmacyIn, user: CurrentUser, db: Db) -> PharmacyOut:
    return PharmacyOut.model_validate(pharmacies.create_pharmacy(db, user, form))


@router.get("/{pharmacy_id}/branches")
def see_branches(access: PharmacyAccess, db: Db) -> list[BranchOut]:
    return [BranchOut.model_validate(branch) for branch in pharmacies.list_branches(db, access)]


@router.post("/{pharmacy_id}/branches", status_code=201)
def add_branch(form: BranchIn, access: StaffManager, db: Db) -> BranchOut:
    return BranchOut.model_validate(pharmacies.create_branch(db, access, form))


@router.get("/{pharmacy_id}/members")
def see_staff(access: StaffManager, db: Db) -> list[MemberOut]:
    return pharmacies.list_members(db, access.pharmacy.id)


@router.post("/{pharmacy_id}/members", status_code=201)
def invite_staff(form: MemberIn, access: StaffManager, db: Db) -> MemberOut:
    return pharmacies.invite(db, access, form)


@router.patch("/{pharmacy_id}/members/{member_id}")
def change_staff(member_id: RecordId, form: MemberChange, access: StaffManager, db: Db) -> MemberOut:
    return pharmacies.change_member(db, access, member_id, form)
