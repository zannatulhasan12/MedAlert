"""The rules for pharmacies, branches and staff."""

from collections.abc import Iterable

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import NO_ACCOUNT_HASH
from app.models import (
    MemberBranch,
    MemberPermission,
    Permission,
    Pharmacy,
    PharmacyBranch,
    PharmacyMember,
    Role,
    RolePermission,
    User,
    UserProfile,
    UserSettings,
)
from app.schemas.pharmacy import (
    BranchIn,
    MemberChange,
    MemberIn,
    MemberOut,
    MyPharmacyOut,
    PharmacyIn,
)
from app.services import audit, email
from app.services.access import Access, permissions_of
from app.services.accounts import find_user


def role_named(db: Session, code: str) -> Role:
    return db.scalars(select(Role).where(Role.code == code)).one()


def create_pharmacy(db: Session, user: User, form: PharmacyIn) -> Pharmacy:
    """The person becomes the owner. Every pharmacy starts with one branch."""
    pharmacy = Pharmacy(**form.model_dump())
    db.add(pharmacy)
    db.flush()
    db.add(
        PharmacyBranch(pharmacy_id=pharmacy.id, name="Main branch", phone=form.phone, address=form.address)
    )
    db.add(
        PharmacyMember(
            pharmacy_id=pharmacy.id, user_id=user.id, role_id=role_named(db, "owner").id, status="active"
        )
    )
    audit.record(db, "pharmacy.created", "pharmacies", pharmacy.id, user_id=user.id, pharmacy_id=pharmacy.id)
    db.commit()
    return pharmacy


# ---------- Branches ----------


def list_branches(db: Session, access: Access) -> list[PharmacyBranch]:
    """The owner sees every branch. Everyone else sees only their own."""
    query = select(PharmacyBranch).where(PharmacyBranch.pharmacy_id == access.pharmacy.id)
    if access.role != "owner":
        mine = select(MemberBranch.branch_id).where(MemberBranch.member_id == access.member.id)
        query = query.where(PharmacyBranch.id.in_(mine))
    return list(db.scalars(query.order_by(PharmacyBranch.id)))


def create_branch(db: Session, access: Access, form: BranchIn) -> PharmacyBranch:
    branch = PharmacyBranch(pharmacy_id=access.pharmacy.id, **form.model_dump())
    db.add(branch)
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        message = "This pharmacy already has a branch with that name."
        raise AppError(409, "branch_name_used", message, {"name": message}) from error
    audit.record(
        db,
        "branch.created",
        "pharmacy_branches",
        branch.id,
        user_id=access.user.id,
        pharmacy_id=access.pharmacy.id,
    )
    db.commit()
    return branch


# ---------- Staff ----------


def list_members(db: Session, pharmacy_id: int, member_id: int | None = None) -> list[MemberOut]:
    query = (
        select(PharmacyMember, User.email, UserProfile.full_name, Role.code)
        .join(User, User.id == PharmacyMember.user_id)
        .join(UserProfile, UserProfile.user_id == User.id)
        .join(Role, Role.id == PharmacyMember.role_id)
        .where(PharmacyMember.pharmacy_id == pharmacy_id)
        .order_by(PharmacyMember.id)
    )
    if member_id is not None:
        query = query.where(PharmacyMember.id == member_id)
    rows = db.execute(query).all()

    branches: dict[int, list[int]] = {}
    extras: dict[int, list[str]] = {}
    ids = [member.id for member, *_ in rows]
    for owner_id, branch_id in db.execute(
        select(MemberBranch.member_id, MemberBranch.branch_id)
        .where(MemberBranch.member_id.in_(ids))
        .order_by(MemberBranch.branch_id)
    ):
        branches.setdefault(owner_id, []).append(branch_id)
    for owner_id, code in db.execute(
        select(MemberPermission.member_id, Permission.code)
        .join(Permission, Permission.id == MemberPermission.permission_id)
        .where(MemberPermission.member_id.in_(ids))
        .order_by(Permission.code)
    ):
        extras.setdefault(owner_id, []).append(code)

    return [
        MemberOut(
            id=member.id,
            email=address,
            full_name=full_name if member.status == "active" else None,
            role=role,
            status=member.status,
            branch_ids=branches.get(member.id, []),
            extra_permissions=extras.get(member.id, []),
        )
        for member, address, full_name, role in rows
    ]


def lock_pharmacy(db: Session, pharmacy_id: int) -> None:
    """Staff changes in one pharmacy wait for each other, so it can never lose its last owner."""
    db.execute(select(Pharmacy.id).where(Pharmacy.id == pharmacy_id).with_for_update())


def invite(db: Session, access: Access, form: MemberIn) -> MemberOut:
    lock_pharmacy(db, access.pharmacy.id)
    user = find_user(db, form.email) or placeholder_user(db, form.email)
    member = db.scalar(
        select(PharmacyMember).where(
            PharmacyMember.pharmacy_id == access.pharmacy.id, PharmacyMember.user_id == user.id
        )
    )
    if member and member.status != "removed":
        message = "This person is already on your staff list."
        raise AppError(409, "already_member", message, {"email": message})

    role = role_named(db, form.role)
    if member is None:
        member = PharmacyMember(pharmacy_id=access.pharmacy.id, user_id=user.id)
        db.add(member)
    member.role_id = role.id
    member.status = "invited"
    db.flush()
    set_branches(db, member, form.role, form.branch_ids)
    set_extra_permissions(db, access, member, form.extra_permissions)
    result = save_member(db, access, member, "member.invited")
    email.send_invitation(form.email, access.pharmacy.name, role.name)
    return result


def placeholder_user(db: Session, address: str) -> User:
    """Lets an owner invite someone who has no account yet, and never tells the owner which it was.

    Nobody can log in with it. When the person registers, it becomes their real account.
    """
    user = User(email=address, password_hash=NO_ACCOUNT_HASH)
    user.profile = UserProfile(full_name=address)
    user.settings = UserSettings()
    db.add(user)
    db.flush()
    return user


def change_member(db: Session, access: Access, member_id: int, form: MemberChange) -> MemberOut:
    lock_pharmacy(db, access.pharmacy.id)
    row = db.execute(
        select(PharmacyMember, Role.code)
        .join(Role, Role.id == PharmacyMember.role_id)
        .where(PharmacyMember.id == member_id, PharmacyMember.pharmacy_id == access.pharmacy.id)
        # Read again after the lock: another owner may have just changed this person.
        .execution_options(populate_existing=True)
    ).one_or_none()
    if row is None or row[0].status == "removed":
        raise AppError(404, "not_found", "Not found.")
    member, old_role = row
    changes = form.model_dump(exclude_unset=True)
    new_role = changes.get("role", old_role)

    leaves_owner_role = old_role == "owner" and (new_role != "owner" or "status" in changes)
    if leaves_owner_role and member.status == "active" and count_owners(db, access.pharmacy.id) == 1:
        raise AppError(409, "last_owner", "A pharmacy must always have an owner.")

    if "status" in changes:
        member.status = "removed"
        set_branches(db, member, "owner", [])
        set_extra_permissions(db, access, member, [])
        return save_member(db, access, member, "member.removed")

    member.role_id = role_named(db, new_role).id
    db.flush()
    if "branch_ids" in changes or new_role != old_role:
        current = db.scalars(select(MemberBranch.branch_id).where(MemberBranch.member_id == member.id)).all()
        set_branches(db, member, new_role, changes.get("branch_ids", current))
    if "extra_permissions" in changes or new_role != old_role:
        # Extra permissions belonged to the old role, so a new role starts without them.
        set_extra_permissions(db, access, member, changes.get("extra_permissions", []))
    return save_member(db, access, member, "member.changed")


def count_owners(db: Session, pharmacy_id: int) -> int:
    return db.scalar(
        select(func.count())
        .select_from(PharmacyMember)
        .join(Role, Role.id == PharmacyMember.role_id)
        .where(
            PharmacyMember.pharmacy_id == pharmacy_id,
            PharmacyMember.status == "active",
            Role.code == "owner",
        )
    )


def set_branches(db: Session, member: PharmacyMember, role: str, branch_ids: Iterable[int]) -> None:
    """The owner works in every branch, so only the other roles get a list."""
    wanted = set() if role == "owner" else set(branch_ids)
    if role != "owner":
        found = db.scalars(
            select(PharmacyBranch.id).where(
                PharmacyBranch.pharmacy_id == member.pharmacy_id, PharmacyBranch.id.in_(wanted)
            )
        ).all()
        if not wanted or len(found) != len(wanted):
            message = "Choose at least one branch of this pharmacy."
            raise AppError(422, "invalid_form", message, {"branch_ids": message})
    db.execute(delete(MemberBranch).where(MemberBranch.member_id == member.id))
    db.add_all(
        MemberBranch(member_id=member.id, branch_id=branch_id, pharmacy_id=member.pharmacy_id)
        for branch_id in wanted
    )
    db.flush()


def set_extra_permissions(db: Session, access: Access, member: PharmacyMember, codes: Iterable[str]) -> None:
    """Only permissions marked "Ask" for this role can be turned on."""
    wanted = set(codes)
    found = db.scalars(
        select(Permission.id)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .where(
            RolePermission.role_id == member.role_id,
            RolePermission.needs_owner_ok.is_(True),
            Permission.code.in_(wanted),
        )
    ).all()
    if len(found) != len(wanted):
        message = "This role cannot be given one of these permissions."
        raise AppError(422, "invalid_form", message, {"extra_permissions": message})
    db.execute(delete(MemberPermission).where(MemberPermission.member_id == member.id))
    db.add_all(
        MemberPermission(member_id=member.id, permission_id=permission_id, granted_by=access.user.id)
        for permission_id in found
    )
    db.flush()


def save_member(db: Session, access: Access, member: PharmacyMember, action: str) -> MemberOut:
    [result] = list_members(db, access.pharmacy.id, member.id)
    audit.record(
        db,
        action,
        "pharmacy_members",
        member.id,
        user_id=access.user.id,
        pharmacy_id=access.pharmacy.id,
        details=result.model_dump(include={"role", "status", "branch_ids", "extra_permissions"}),
    )
    db.commit()
    return result


# ---------- The person's own side ----------


def my_pharmacies(db: Session, user: User) -> list[MyPharmacyOut]:
    rows = db.execute(
        select(PharmacyMember, Pharmacy, Role.code)
        .join(Pharmacy, Pharmacy.id == PharmacyMember.pharmacy_id)
        .join(Role, Role.id == PharmacyMember.role_id)
        .where(PharmacyMember.user_id == user.id, PharmacyMember.status != "removed")
        .order_by(PharmacyMember.id)
    )
    return [
        MyPharmacyOut(
            pharmacy_id=pharmacy.id,
            name=pharmacy.name,
            pharmacy_status=pharmacy.status,
            role=role,
            status=member.status,
            permissions=sorted(permissions_of(db, member)) if member.status == "active" else [],
        )
        for member, pharmacy, role in rows.all()
    ]


def answer_invitation(db: Session, user: User, pharmacy_id: int, *, accept: bool) -> None:
    lock_pharmacy(db, pharmacy_id)
    member = db.scalar(
        select(PharmacyMember).where(
            PharmacyMember.user_id == user.id,
            PharmacyMember.pharmacy_id == pharmacy_id,
            PharmacyMember.status == "invited",
        )
    )
    if member is None:
        raise AppError(404, "not_found", "Not found.")
    member.status = "active" if accept else "removed"
    audit.record(
        db,
        "member.accepted" if accept else "member.declined",
        "pharmacy_members",
        member.id,
        user_id=user.id,
        pharmacy_id=pharmacy_id,
    )
    db.commit()
