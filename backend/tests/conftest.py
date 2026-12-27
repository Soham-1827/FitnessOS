"""Shared fixtures. Every worker gets its own migrated PostgreSQL database.

Tests let the app open and commit its own transactions, exactly as in production, and the
database is emptied before each test that uses it.
"""

import os
import random
import socket
from collections.abc import Callable, Iterator
from typing import Any

import pytest

from tests.support.clock import KOLKATA, Clock
from tests.support.database import as_text, create_empty, exclusive, migrate, worker_url

TEST_URL = worker_url(os.environ.get("PYTEST_XDIST_WORKER", ""))

# Set before the app is imported. Real variables win over the developer's .env file, so a private
# token, API key or database URL in there can never reach a test. Blank means unset.
os.environ.update(
    DATABASE_URL=as_text(TEST_URL),
    APP_TIMEZONE=KOLKATA,
    FRONTEND_ORIGINS="http://localhost:3000,http://127.0.0.1:3000",
    ALLOWED_HOSTS="",
    INGEST_TOKEN="",
    LLM_PROVIDER="",
    LLM_MODEL="",
    ANTHROPIC_API_KEY="",
    OPENAI_API_KEY="",
    GEMINI_API_KEY="",
    MCP_ALLOW_WRITES="true",
)

from fastapi.testclient import TestClient  # noqa: E402

from app.config import AppConfig, get_config  # noqa: E402
from app.db import get_engine  # noqa: E402
from app.main import create_app  # noqa: E402
from app.time import get_now  # noqa: E402
from tests.support.api import Api  # noqa: E402
from tests.support.store import Store  # noqa: E402

LOCAL_URL = "http://localhost:8000"
LOOPBACK = "127.0.0.1"


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """TEST_ORDER_SEED=7 pytest ... shuffles the tests, to catch any that depend on each other."""
    seed = os.environ.get("TEST_ORDER_SEED")
    if seed:
        random.Random(seed).shuffle(items)


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Python sockets may not connect anywhere. Postgres is unaffected: libpq is not Python."""

    def refuse(_: socket.socket, address: object) -> None:
        raise AssertionError(f"A test tried to open a network connection to {address!r}")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse)


@pytest.fixture(scope="session")
def database() -> Iterator[Store]:
    with exclusive(TEST_URL):
        create_empty(TEST_URL)
        migrate(TEST_URL)
        engine = get_engine()
        assert engine.url.database == TEST_URL.database
        yield Store(engine)
        engine.dispose()


@pytest.fixture
def store(database: Store) -> Store:
    database.wipe()
    return database


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def make_client(store: Store, clock: Clock) -> Iterator[Callable[..., TestClient]]:
    """`make_client(client_host="192.168.1.5", ingest_token="t")` builds an app with that config.

    A new app per client also means a new rate-limit window per test.
    """
    opened: list[TestClient] = []

    def build(client_host: str = LOOPBACK, base_url: str = LOCAL_URL, **config: Any) -> TestClient:
        settings = AppConfig(**config)
        app = create_app(settings)
        app.dependency_overrides[get_config] = lambda: settings
        app.dependency_overrides[get_now] = clock
        client = TestClient(app, base_url=base_url, client=(client_host, 50000))
        client.__enter__()
        opened.append(client)
        return client

    yield build
    for client in opened:
        client.__exit__(None, None, None)


@pytest.fixture
def client(make_client: Callable[..., TestClient]) -> TestClient:
    return make_client()


@pytest.fixture
def api(client: TestClient) -> Api:
    return Api(client)
