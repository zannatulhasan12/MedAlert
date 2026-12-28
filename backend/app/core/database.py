from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    connect_args={"connect_timeout": 5},
    # Keeps emails and password hashes out of error messages and logs.
    hide_parameters=True,
)

SessionLocal = sessionmaker(engine, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """Gives one request its own database session, and closes it afterwards."""
    with SessionLocal() as db:
        yield db
