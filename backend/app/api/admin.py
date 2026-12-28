"""Addresses only the Super Admin can use. They never show a pharmacy's stock, sales or staff."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import Db, RecordId, SuperAdmin
from app.schemas.pharmacy import PharmacyChange, PharmacyOut, PharmacyPage, UserChange, UserPage, UserRow
from app.services import admin

router = APIRouter(prefix="/api/admin", tags=["Super Admin"])

Page = Annotated[int, Query(ge=1, le=1_000_000)]
PageSize = Annotated[int, Query(ge=1, le=100)]


@router.get("/users")
def see_users(_: SuperAdmin, db: Db, page: Page = 1, page_size: PageSize = 20) -> UserPage:
    return admin.list_users(db, page, page_size)


@router.patch("/users/{user_id}")
def turn_user_off_or_on(user_id: RecordId, form: UserChange, me: SuperAdmin, db: Db) -> UserRow:
    return admin.set_user_active(db, me, user_id, form.is_active)


@router.get("/pharmacies")
def see_pharmacies(_: SuperAdmin, db: Db, page: Page = 1, page_size: PageSize = 20) -> PharmacyPage:
    return admin.list_pharmacies(db, page, page_size)


@router.patch("/pharmacies/{pharmacy_id}")
def turn_pharmacy_off_or_on(
    pharmacy_id: RecordId, form: PharmacyChange, me: SuperAdmin, db: Db
) -> PharmacyOut:
    return admin.set_pharmacy_status(db, me, pharmacy_id, form.status)
