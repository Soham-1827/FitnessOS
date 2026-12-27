"""Database engine and session handling."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_config


@lru_cache
def get_engine() -> Engine:
    # Without this, timestamps come back in whatever timezone the Postgres server happens to use.
    return create_engine(
        get_config().database_url,
        pool_pre_ping=True,
        connect_args={"options": "-c timezone=UTC"},
    )


@lru_cache
def get_sessionmaker() -> sessionmaker[Session]:
    return sessionmaker(get_engine(), expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """One transaction per request: commit on success, roll back on any error.

    A service may commit or roll back earlier itself, as failed imports do to keep their audit row.
    """
    with get_sessionmaker()() as session:
        try:
            yield session
            session.commit()
        except BaseException:
            session.rollback()
            raise
