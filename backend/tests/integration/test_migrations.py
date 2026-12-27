"""The schema comes from Alembic, so it is checked against the models and in both directions."""

import contextlib
import io
from collections.abc import Iterator

import pytest
from sqlalchemy import CheckConstraint, create_engine, inspect
from sqlalchemy.engine import URL

from alembic import command
from app.models import Base
from tests.conftest import TEST_URL
from tests.support.database import alembic_config, as_text, create_empty, drop, migrate


@pytest.fixture
def url() -> Iterator[URL]:
    """A database of its own, so the shared one is never left half migrated."""
    scratch = TEST_URL.set(database=f"{TEST_URL.database}_migrations")
    create_empty(scratch)
    yield scratch
    drop(scratch)


def tables(url: URL) -> set[str]:
    engine = create_engine(as_text(url))
    names = set(inspect(engine).get_table_names())
    engine.dispose()
    return names


def test_up_down_and_up_again(url: URL) -> None:
    expected = {*Base.metadata.tables, "alembic_version"}
    migrate(url)
    assert tables(url) == expected
    command.downgrade(alembic_config(url), "base")
    assert tables(url) == {"alembic_version"}
    migrate(url)
    assert tables(url) == expected


def test_no_drift_from_the_models(url: URL) -> None:
    migrate(url)
    with contextlib.redirect_stdout(io.StringIO()):
        command.check(alembic_config(url))  # raises if autogenerate finds a difference


def test_check_constraints_match_the_models(url: URL) -> None:
    # Alembic does not compare these
    migrate(url)
    engine = create_engine(as_text(url))
    inspector = inspect(engine)
    for name, table in Base.metadata.tables.items():
        wanted = {str(c.name) for c in table.constraints if isinstance(c, CheckConstraint)}
        found = {str(c["name"]) for c in inspector.get_check_constraints(name)}
        assert found == wanted, name
    engine.dispose()


def test_there_is_one_head(url: URL) -> None:
    from alembic.script import ScriptDirectory

    assert len(ScriptDirectory.from_config(alembic_config(url)).get_heads()) == 1
