from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT


def test_tables_match_the_models() -> None:
    command.check(Config(PROJECT_ROOT / "backend" / "alembic.ini"))


def test_roles_have_the_planned_permissions(db: Session) -> None:
    rows = db.execute(
        text(
            "SELECT r.code, count(*) FILTER (WHERE NOT needs_owner_ok), count(*) FILTER (WHERE needs_owner_ok) "
            "FROM role_permissions JOIN roles r ON r.id = role_id GROUP BY r.code"
        )
    )
    # Counted from the table in design Part 7: allowed at once, and only if the owner agrees.
    assert {code: (allowed, ask) for code, allowed, ask in rows} == {
        "owner": (17, 0),
        "pharmacist": (10, 3),
        "inventory_manager": (7, 0),
        "cashier": (2, 1),
    }
