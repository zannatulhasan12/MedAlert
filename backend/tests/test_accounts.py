from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update

from app.models import User, UserSession, UserToken
from tests.conftest import EMAIL, PASSWORD

NEW_PASSWORD = "a different password"


def register(client, email=EMAIL, password=PASSWORD):
    return client.post(
        "/api/auth/register", json={"email": email, "password": password, "full_name": "Test Person"}
    )


def login(client, email=EMAIL, password=PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def error_code(response) -> str:
    return response.json()["error"]["code"]


def test_register_confirm_login_logout(client, db, emailed_code) -> None:
    assert register(client, email="Test-Person@Example.com").status_code == 202
    code = emailed_code()

    assert error_code(login(client)) == "email_not_confirmed"
    assert client.post("/api/auth/verify-email", json={"token": code}).status_code == 200
    assert error_code(client.post("/api/auth/verify-email", json={"token": code})) == "link_not_valid"

    response = login(client, email="TEST-person@example.com")
    assert response.status_code == 200
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "Secure" in cookie and "SameSite=lax" in cookie
    assert client.get("/api/me").json()["email"] == EMAIL

    token = client.cookies["medalert_session"]
    assert client.post("/api/auth/logout").status_code == 200
    old_cookie = {"cookie": f"medalert_session={token}"}
    assert error_code(client.get("/api/me", headers=old_cookie)) == "not_logged_in"


def test_secrets_are_not_stored(logged_in, db) -> None:
    user = db.scalar(select(User).where(User.email == EMAIL))
    session = db.scalar(select(UserSession).where(UserSession.user_id == user.id))

    assert user.password_hash.startswith("$argon2id$")
    assert session.token_hash != logged_in.cookies["medalert_session"]


def test_registering_a_used_email_gives_the_same_answer(logged_in, capsys) -> None:
    new = register(logged_in, email="someone-else@example.com")
    capsys.readouterr()
    used = register(logged_in, password=NEW_PASSWORD)

    assert (used.status_code, used.json()) == (new.status_code, new.json())
    assert "You already have a MedAlert account" in capsys.readouterr().out
    assert login(logged_in).status_code == 200  # the old password still works


def test_registering_again_before_confirming_cancels_the_first_link(client, emailed_code) -> None:
    register(client, password=NEW_PASSWORD)
    first = emailed_code()
    register(client)
    second = emailed_code()

    assert error_code(client.post("/api/auth/verify-email", json={"token": first})) == "link_not_valid"
    client.post("/api/auth/verify-email", json={"token": second})
    assert error_code(login(client, password=NEW_PASSWORD)) == "wrong_login"
    assert login(client).status_code == 200


def test_five_wrong_passwords_lock_the_account(logged_in, db) -> None:
    unknown = login(logged_in, email="nobody@example.com")
    for _ in range(5):
        wrong = login(logged_in, password="wrong password")
        assert (wrong.status_code, wrong.json()["error"]["message"]) == (
            401,
            unknown.json()["error"]["message"],
        )

    assert error_code(login(logged_in)) == "wrong_login"  # even the right password has to wait

    db.execute(update(User).where(User.email == EMAIL).values(locked_until=datetime.now(UTC)))
    assert login(logged_in).status_code == 200


def test_reset_password(logged_in, emailed_code) -> None:
    unknown = logged_in.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
    known = logged_in.post("/api/auth/forgot-password", json={"email": EMAIL})
    assert (unknown.status_code, unknown.json()) == (known.status_code, known.json())

    form = {"token": emailed_code(), "password": NEW_PASSWORD}
    assert logged_in.post("/api/auth/reset-password", json=form).status_code == 200
    assert error_code(logged_in.post("/api/auth/reset-password", json=form)) == "link_not_valid"

    assert error_code(logged_in.get("/api/me")) == "not_logged_in"  # every device is logged out
    assert error_code(login(logged_in)) == "wrong_login"
    assert login(logged_in, password=NEW_PASSWORD).status_code == 200


def test_links_expire_and_only_work_for_their_own_purpose(logged_in, db, emailed_code) -> None:
    logged_in.post("/api/auth/forgot-password", json={"email": EMAIL})
    code = emailed_code()
    assert error_code(logged_in.post("/api/auth/verify-email", json={"token": code})) == "link_not_valid"

    db.execute(update(UserToken).values(expires_at=datetime.now(UTC)))
    form = {"token": code, "password": NEW_PASSWORD}
    assert error_code(logged_in.post("/api/auth/reset-password", json=form)) == "link_not_valid"


def test_logins_end(logged_in, db) -> None:
    now = datetime.now(UTC)
    for ended in ({"last_used_at": now - timedelta(days=7)}, {"expires_at": now}):
        assert login(logged_in).status_code == 200
        assert logged_in.get("/api/me").status_code == 200
        db.execute(update(UserSession).values(**ended))
        db.expire_all()
        assert error_code(logged_in.get("/api/me")) == "not_logged_in"


def test_a_turned_off_account_cannot_be_used(logged_in, db) -> None:
    db.execute(update(User).where(User.email == EMAIL).values(is_active=False))
    db.expire_all()

    assert error_code(logged_in.get("/api/me")) == "not_logged_in"
    assert error_code(login(logged_in)) == "account_off"


def test_profile_and_settings(logged_in) -> None:
    changed = logged_in.patch("/api/me", json={"phone": "+880 1700 000000"}).json()
    assert (changed["full_name"], changed["phone"]) == ("Test Person", "+880 1700 000000")
    assert logged_in.patch("/api/me", json={"phone": None}).json()["phone"] is None
    assert logged_in.patch("/api/me", json={"full_name": None}).status_code == 422
    assert logged_in.patch("/api/me", json={"full_name": "a\x00b"}).status_code == 422

    assert logged_in.get("/api/me/settings").json() == {
        "timezone": "Asia/Dhaka",
        "expiry_notice_days": [90, 60, 30, 7],
        "expiry_notices_on": True,
        "reminder_notices_on": True,
    }
    changed = logged_in.patch(
        "/api/me/settings", json={"expiry_notice_days": [14], "timezone": "Europe/London"}
    )
    assert (changed.json()["expiry_notice_days"], changed.json()["timezone"]) == ([14], "Europe/London")
    assert logged_in.patch("/api/me/settings", json={"timezone": "Moon/Base"}).status_code == 422


def test_profile_needs_a_login(client) -> None:
    for method, path in [("GET", "/api/me"), ("PATCH", "/api/me"), ("GET", "/api/me/settings")]:
        response = client.request(method, path, json={})
        assert (response.status_code, error_code(response)) == (401, "not_logged_in")


def test_form_errors_name_the_box_and_hide_what_was_typed(client) -> None:
    response = register(client, email="not an email", password="short")

    assert response.status_code == 422
    assert set(response.json()["error"]["fields"]) == {"email", "password"}
    assert "short" not in response.text
    assert (
        client.post("/api/auth/login", content="{", headers={"content-type": "application/json"}).status_code
        == 400
    )


def test_other_websites_cannot_change_data(logged_in) -> None:
    for headers in ({"sec-fetch-site": "cross-site"}, {"origin": "https://bad.example"}):
        response = logged_in.patch("/api/me", json={"full_name": "Changed"}, headers=headers)
        assert (response.status_code, error_code(response)) == (403, "wrong_website")
    own_site = {"sec-fetch-site": "same-origin", "origin": "https://testserver"}
    assert logged_in.patch("/api/me", json={"full_name": "Changed"}, headers=own_site).status_code == 200


def test_a_bug_gives_a_safe_message(client, monkeypatch) -> None:
    def broken(*_):
        raise RuntimeError("secret detail")

    monkeypatch.setattr("app.services.accounts.login", broken)
    response = login(client)

    assert (response.status_code, error_code(response)) == (500, "server_error")
    assert "secret detail" not in response.text
