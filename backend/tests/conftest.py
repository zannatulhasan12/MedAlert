"""Shared test tools. Each test runs in one transaction that is undone at the end,
so tests never leave anything in your database."""

import re
from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.database import engine, get_db
from app.main import app

EMAIL = "test-person@example.com"
PASSWORD = "correct horse battery"


@pytest.fixture
def db() -> Iterator[Session]:
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(connection, join_transaction_mode="create_savepoint", expire_on_commit=False) as session:
            yield session
        transaction.rollback()


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app, base_url="https://testserver")
    app.dependency_overrides.clear()


@pytest.fixture
def emailed_code(capsys: pytest.CaptureFixture[str]) -> Callable[[], str]:
    """Reads the code from the last email that was printed."""
    return lambda: re.findall(r"^Code: (\S+)$", capsys.readouterr().out, re.MULTILINE)[-1]


@pytest.fixture
def new_person(client: TestClient, emailed_code: Callable[[], str]) -> Callable[[str], TestClient]:
    """Registers a person and returns their own logged-in browser."""

    def make(email: str) -> TestClient:
        browser = TestClient(app, base_url="https://testserver")
        browser.post(
            "/api/auth/register", json={"email": email, "password": PASSWORD, "full_name": "Test Person"}
        )
        browser.post("/api/auth/verify-email", json={"token": emailed_code()})
        assert browser.post("/api/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
        return browser

    return make


@pytest.fixture
def logged_in(new_person: Callable[[str], TestClient]) -> TestClient:
    return new_person(EMAIL)
