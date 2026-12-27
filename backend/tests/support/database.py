"""One throwaway PostgreSQL database per test worker, migrated with Alembic."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg
from alembic.config import Config
from psycopg import sql
from sqlalchemy.engine import URL, make_url

from alembic import command

BACKEND = Path(__file__).resolve().parents[2]
DEFAULT_URL = "postgresql+psycopg://fitness:fitness@127.0.0.1:5432/fitness_os_test"
LOCK_KEY = 0x0F17
LOCK_TIMEOUT = "120s"


class NotATestDatabaseError(RuntimeError):
    pass


def require_test_database(url: URL) -> URL:
    """The suite wipes its database, so anything not clearly a test database is refused."""
    if "test" not in (url.database or ""):
        raise NotATestDatabaseError(
            f"Refusing to run tests on database {url.database!r}: its name must contain 'test'."
        )
    return url


def worker_url(worker: str = "", raw: str | None = None) -> URL:
    url = make_url(raw or os.environ.get("TEST_DATABASE_URL") or DEFAULT_URL)
    name = f"{url.database}_{worker}" if worker else url.database
    return require_test_database(url.set(database=name))


def as_text(url: URL) -> str:
    return url.render_as_string(hide_password=False)


def connect(url: URL, database: str | None = None) -> psycopg.Connection:
    return psycopg.connect(
        host=url.host,
        port=url.port or 5432,
        user=url.username,
        password=url.password,
        dbname=database or url.database,
        autocommit=True,
    )


def create_empty(url: URL) -> None:
    """Create the database if needed and drop everything in it."""
    require_test_database(url)
    name = sql.Identifier(url.database or "")
    with connect(url, "postgres") as conn:
        found = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", [url.database])
        if found.fetchone() is None:
            conn.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(name))
        # Tests do not need to survive a power cut, and this makes every commit cheaper.
        conn.execute(sql.SQL("ALTER DATABASE {} SET synchronous_commit = off").format(name))
    with connect(url) as conn:
        conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
        conn.execute("CREATE SCHEMA public")


def drop(url: URL) -> None:
    require_test_database(url)
    with connect(url, "postgres") as conn:
        conn.execute(
            sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(
                sql.Identifier(url.database or "")
            )
        )


@contextmanager
def exclusive(url: URL) -> Iterator[None]:
    """Two test runs at once would share a database, so the second waits for the first."""
    with connect(url, "postgres") as conn:
        conn.execute(sql.SQL("SET lock_timeout = {}").format(sql.Literal(LOCK_TIMEOUT)))
        conn.execute("SELECT pg_advisory_lock(%s, hashtext(%s))", [LOCK_KEY, url.database])
        yield


def alembic_config(url: URL) -> Config:
    config = Config()
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    config.set_main_option("path_separator", "os")
    config.set_main_option("sqlalchemy.url", as_text(url).replace("%", "%%"))
    return config


def migrate(url: URL, revision: str = "head") -> None:
    command.upgrade(alembic_config(url), revision)
