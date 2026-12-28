import pytest
from sqlalchemy import select, update

from app.models import AuditLog, User
from app.services.admin import make_super_admin
from tests.conftest import EMAIL

STAFF = "test-staff@example.com"


def error_code(response) -> str:
    return response.json()["error"]["code"]


@pytest.fixture
def pharmacy(logged_in):
    """A pharmacy owned by the logged_in person: its address, and its first branch."""
    created = logged_in.post("/api/pharmacies", json={"name": "Test Pharmacy"})
    assert created.status_code == 201
    address = f"/api/pharmacies/{created.json()['id']}"
    [branch] = logged_in.get(f"{address}/branches").json()
    return address, branch["id"]


def invite(owner, pharmacy, **changes):
    address, branch = pharmacy
    form = {"email": STAFF, "role": "cashier", "branch_ids": [branch], **changes}
    return owner.post(f"{address}/members", json=form)


def join(owner, pharmacy, person, **changes) -> str:
    """Invites and accepts. Returns the address of the new staff member."""
    member = invite(owner, pharmacy, **changes)
    assert member.status_code == 201, member.text
    number = pharmacy[0].rsplit("/", 1)[1]
    assert person.post(f"/api/me/pharmacies/{number}/accept").status_code == 200
    return f"{pharmacy[0]}/members/{member.json()['id']}"


def test_registering_a_pharmacy_makes_you_the_owner(logged_in, pharmacy) -> None:
    [mine] = logged_in.get("/api/me/pharmacies").json()

    assert (mine["name"], mine["role"], mine["status"]) == ("Test Pharmacy", "owner", "active")
    assert len(mine["permissions"]) == 17


def test_staff_must_accept_before_they_get_in(logged_in, pharmacy, new_person) -> None:
    staff = new_person(STAFF)
    member = invite(logged_in, pharmacy).json()
    assert (member["status"], member["full_name"]) == ("invited", None)

    [mine] = staff.get("/api/me/pharmacies").json()
    assert (mine["status"], mine["permissions"]) == ("invited", [])
    assert staff.get(f"{pharmacy[0]}/branches").status_code == 404

    assert staff.post(f"/api/me/pharmacies/{mine['pharmacy_id']}/accept").status_code == 200
    assert staff.get("/api/me/pharmacies").json()[0]["permissions"] == ["sales.create", "sales.view_own"]
    assert len(staff.get(f"{pharmacy[0]}/branches").json()) == 1


def test_declining_an_invitation(logged_in, pharmacy, new_person) -> None:
    staff = new_person(STAFF)
    invite(logged_in, pharmacy)
    number = pharmacy[0].rsplit("/", 1)[1]

    assert staff.post(f"/api/me/pharmacies/{number}/decline").status_code == 200
    assert staff.get("/api/me/pharmacies").json() == []
    assert staff.post(f"/api/me/pharmacies/{number}/accept").status_code == 404
    assert invite(logged_in, pharmacy).status_code == 201  # they can be asked again


def test_inviting_someone_without_an_account_looks_the_same(logged_in, pharmacy, new_person) -> None:
    new_person("has-account@example.com")
    known = invite(logged_in, pharmacy, email="has-account@example.com").json()
    unknown = invite(logged_in, pharmacy).json()
    assert {**known, "id": 0, "email": ""} == {**unknown, "id": 0, "email": ""}

    staff = new_person(STAFF)  # registers later, and the invitation is waiting
    assert staff.get("/api/me").json()["full_name"] == "Test Person"
    assert staff.get("/api/me/pharmacies").json()[0]["status"] == "invited"


@pytest.mark.parametrize("role", ["pharmacist", "inventory_manager", "cashier"])
def test_only_the_owner_manages_staff(logged_in, pharmacy, new_person, role) -> None:
    staff = new_person(STAFF)
    member = join(logged_in, pharmacy, staff, role=role)
    address = pharmacy[0]

    for method, path, form in [
        ("GET", f"{address}/members", None),
        ("POST", f"{address}/members", {"email": "x@example.com", "role": "owner"}),
        ("PATCH", member, {"role": "owner"}),
        ("POST", f"{address}/branches", {"name": "New"}),
    ]:
        response = staff.request(method, path, json=form)
        assert (response.status_code, error_code(response)) == (403, "not_allowed")


def test_another_pharmacy_sees_nothing(logged_in, pharmacy, new_person) -> None:
    stranger = new_person("test-stranger@example.com")
    stranger.post("/api/pharmacies", json={"name": "Other Pharmacy"})
    number = stranger.get("/api/me/pharmacies").json()[0]["pharmacy_id"]
    member = invite(logged_in, pharmacy).json()["id"]

    assert stranger.get(f"{pharmacy[0]}/branches").status_code == 404
    assert stranger.get(f"{pharmacy[0]}/members").status_code == 404
    # Their own pharmacy's address does not open someone else's staff or branches either.
    other = f"/api/pharmacies/{number}"
    assert stranger.patch(f"{other}/members/{member}", json={"role": "owner"}).status_code == 404
    assert invite(stranger, (other, pharmacy[1])).status_code == 422


def test_staff_see_only_their_own_branches(logged_in, pharmacy, new_person) -> None:
    address, first = pharmacy
    second = logged_in.post(f"{address}/branches", json={"name": "Second"}).json()["id"]
    assert error_code(logged_in.post(f"{address}/branches", json={"name": "Second"})) == "branch_name_used"
    staff = new_person(STAFF)
    member = join(logged_in, pharmacy, staff)

    assert [branch["id"] for branch in staff.get(f"{address}/branches").json()] == [first]
    assert logged_in.patch(member, json={"branch_ids": [second]}).json()["branch_ids"] == [second]
    assert [branch["id"] for branch in staff.get(f"{address}/branches").json()] == [second]
    assert logged_in.patch(member, json={"branch_ids": []}).status_code == 422
    assert len(logged_in.get(f"{address}/branches").json()) == 2


def test_extra_permissions(logged_in, pharmacy, new_person) -> None:
    staff = new_person(STAFF)
    member = join(logged_in, pharmacy, staff, extra_permissions=["sales.discount"])

    def allowed() -> list[str]:
        return staff.get("/api/me/pharmacies").json()[0]["permissions"]

    assert "sales.discount" in allowed()
    for code in ("reports.money", "stock.adjust", "nonsense"):  # never possible for a cashier
        assert logged_in.patch(member, json={"extra_permissions": [code]}).status_code == 422
    assert "sales.discount" in allowed()  # a refused change changes nothing

    logged_in.patch(member, json={"role": "pharmacist"})
    assert "sales.discount" not in allowed()  # a new role starts clean
    assert "sales.return" in allowed()


def test_removing_staff_works_at_once(logged_in, pharmacy, new_person) -> None:
    staff = new_person(STAFF)
    member = join(logged_in, pharmacy, staff, extra_permissions=["sales.discount"])
    assert error_code(invite(logged_in, pharmacy)) == "already_member"

    assert logged_in.patch(member, json={"status": "removed"}).status_code == 200
    assert staff.get(f"{pharmacy[0]}/branches").status_code == 404
    assert logged_in.patch(member, json={"role": "owner"}).status_code == 404
    assert staff.get("/api/me").status_code == 200  # their own account stays

    assert invite(logged_in, pharmacy).json()["extra_permissions"] == []


def test_a_pharmacy_always_has_an_owner(logged_in, pharmacy, new_person) -> None:
    address, branch = pharmacy
    [me] = logged_in.get(f"{address}/members").json()
    own = f"{address}/members/{me['id']}"
    to_cashier = {"role": "cashier", "branch_ids": [branch]}

    invited = invite(logged_in, pharmacy, role="owner").json()  # not accepted yet, so it does not count
    assert error_code(logged_in.patch(own, json={"status": "removed"})) == "last_owner"
    assert error_code(logged_in.patch(own, json=to_cashier)) == "last_owner"
    assert (
        logged_in.patch(f"{address}/members/{invited['id']}", json={"status": "removed"}).status_code == 200
    )

    join(logged_in, pharmacy, new_person(STAFF), role="owner")
    assert logged_in.patch(own, json=to_cashier).json()["role"] == "cashier"


def test_staff_changes_are_written_in_the_audit_log(logged_in, pharmacy, new_person, db) -> None:
    member = join(logged_in, pharmacy, new_person(STAFF))
    response = logged_in.patch(member, json={"status": "removed"})

    number = int(pharmacy[0].rsplit("/", 1)[1])
    rows = db.scalars(select(AuditLog).where(AuditLog.pharmacy_id == number).order_by(AuditLog.id)).all()
    assert [row.action for row in rows] == [
        "pharmacy.created",
        "member.invited",
        "member.accepted",
        "member.removed",
    ]
    assert rows[1].details["role"] == "cashier"
    assert rows[-1].request_id == response.headers["x-request-id"]


def test_super_admin(logged_in, pharmacy, new_person, db) -> None:
    admin = new_person("test-admin@example.com")
    for path in ("/api/admin/users", "/api/admin/pharmacies"):
        assert error_code(admin.get(path)) == "not_allowed"
    make_super_admin(db, db.scalar(select(User).where(User.email == "test-admin@example.com")))

    number = pharmacy[0].rsplit("/", 1)[1]
    assert admin.get("/api/admin/users?page_size=1").json()["total"] >= 2
    assert admin.get("/api/admin/pharmacies").json()["total"] >= 1
    assert admin.get(f"{pharmacy[0]}/members").status_code == 404  # no hidden way into a pharmacy

    turned_off = admin.patch(f"/api/admin/pharmacies/{number}", json={"status": "suspended"})
    assert turned_off.json()["status"] == "suspended"
    assert error_code(logged_in.get(f"{pharmacy[0]}/branches")) == "pharmacy_off"
    admin.patch(f"/api/admin/pharmacies/{number}", json={"status": "active"})
    assert logged_in.get(f"{pharmacy[0]}/branches").status_code == 200

    owner_id = logged_in.get("/api/me").json()["id"]
    assert admin.patch(f"/api/admin/users/{owner_id}", json={"is_active": False}).json()["is_active"] is False
    assert logged_in.get("/api/me").status_code == 401
    own_id = admin.get("/api/me").json()["id"]
    assert error_code(admin.patch(f"/api/admin/users/{own_id}", json={"is_active": False})) == "own_account"


def test_nobody_can_make_themselves_super_admin(logged_in, db) -> None:
    logged_in.patch("/api/me", json={"is_super_admin": True})
    assert logged_in.get("/api/me").json()["is_super_admin"] is False

    db.execute(update(User).where(User.email == EMAIL).values(is_super_admin=True))
    db.expire_all()
    assert logged_in.get("/api/admin/users").status_code == 200
