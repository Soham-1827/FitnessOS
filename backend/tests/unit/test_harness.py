"""The suite wipes its database, so the guard that keeps it off the real one is tested too."""

import os
import socket

import pytest

from app.config import get_config
from tests.support.database import NotATestDatabaseError, create_empty, drop, worker_url

REAL = "postgresql+psycopg://fitness:fitness@127.0.0.1:5432/fitness_os"


def test_refuses_the_real_database() -> None:
    with pytest.raises(NotATestDatabaseError):
        worker_url("", REAL)
    with pytest.raises(NotATestDatabaseError):
        worker_url("gw0", REAL)


def test_refuses_to_empty_or_drop_the_real_database() -> None:
    url = worker_url("", f"{REAL}_test").set(database="fitness_os")
    with pytest.raises(NotATestDatabaseError):
        create_empty(url)
    with pytest.raises(NotATestDatabaseError):
        drop(url)


def test_each_worker_has_its_own_database() -> None:
    assert worker_url("gw3", f"{REAL}_test").database == "fitness_os_test_gw3"
    assert worker_url("", f"{REAL}_test").database == "fitness_os_test"


def test_the_app_is_configured_for_the_test_database() -> None:
    assert "test" in get_config().database_url.rsplit("/", 1)[-1]
    assert get_config().database_url == os.environ["DATABASE_URL"]
    assert get_config().llm_provider is None
    assert get_config().ingest_token is None


def test_network_is_blocked() -> None:
    with socket.socket() as sock, pytest.raises(AssertionError, match="network"):
        sock.connect(("192.0.2.1", 443))
