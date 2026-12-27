"""The MCP server's tools, called in process through a FastMCP client."""

import asyncio
import json
import os
from typing import Any

import pytest
from fastmcp import Client
from fastmcp.client.transports import PythonStdioTransport

import mcp_server
from app.config import AppConfig
from app.models import WaterLog
from tests.support.api import Api
from tests.support.arrange import add_event, metrics
from tests.support.clock import Clock, local
from tests.support.database import BACKEND
from tests.support.store import Store

READS = {"get_daily_summary", "get_upcoming_events", "get_trends"}
WRITES = {"log_quick_entry"}


@pytest.fixture
def server(store: Store, clock: Clock, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setattr(mcp_server, "get_now", clock)
    return mcp_server.build_server(AppConfig())


def names(server: Any) -> set[str]:
    async def run() -> set[str]:
        async with Client(server) as client:
            return {tool.name for tool in await client.list_tools()}

    return asyncio.run(run())


def call(server: Any, name: str, **arguments: Any) -> str:
    """The text a chat client would show the model."""

    async def run() -> Any:
        async with Client(server) as client:
            return await client.call_tool(name, arguments, raise_on_error=False)

    result = asyncio.run(run())
    return "\n".join(getattr(block, "text", "") for block in result.content)


def quick_entry(server: Any, text: str) -> str:
    return call(server, "log_quick_entry", text=text)


def test_tools(server: Any) -> None:
    assert names(server) == READS | WRITES


def test_read_only_mode_has_no_write_tool(server: Any, store: Store) -> None:
    read_only = mcp_server.build_server(AppConfig(mcp_allow_writes=False))
    assert names(read_only) == READS
    quick_entry(read_only, "drank 500ml water")
    assert store.count(WaterLog) == 0


def test_daily_summary_matches_the_app(server: Any, api: Api, store: Store) -> None:
    metrics(store, range(10), sleep_hours=7.5, hrv=60)
    api.post("/api/water", {"amount_ml": 1234})
    said = call(server, "get_daily_summary")
    json.loads(said)
    today = api.today()
    assert "2026-03-18" in said
    assert str(today["briefing"]["readiness"]["score"]) in said
    assert today["briefing"]["adjustment"]["headline"] in json.dumps(
        json.loads(said), ensure_ascii=False
    )


def test_upcoming_events(server: Any, api: Api) -> None:
    assert "My race" not in call(server, "get_upcoming_events")
    add_event(api, "race", local("2026-03-19 07:00"))
    add_event(api, "trip", local("2026-03-10 07:00"), local("2026-03-11 07:00"))
    said = call(server, "get_upcoming_events")
    assert "My race" in said
    assert "My trip" not in said


def test_trends_leave_out_days_without_data(server: Any, store: Store) -> None:
    metrics(store, [1, 3], hrv=60)
    said = json.loads(call(server, "get_trends", days=7))
    daily = {series["metric"]: series["daily"] for series in said["series"]}
    assert daily["hrv"] == {"2026-03-15": 60, "2026-03-17": 60}
    assert daily["steps"] == {}


@pytest.mark.parametrize("days", [6, 91, "many"])
def test_trends_over_too_few_or_too_many_days(server: Any, days: object) -> None:
    said = call(server, "get_trends", days=days)
    assert "series" not in said
    assert "Traceback" not in said


def test_a_crash_keeps_its_details_to_itself(server: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken() -> None:
        raise RuntimeError("password=hunter2")

    monkeypatch.setattr(mcp_server, "get_sessionmaker", broken)
    said = call(server, "get_daily_summary")
    assert said
    assert "hunter2" not in said


def test_over_stdio_as_a_chat_client_starts_it(store: Store) -> None:
    """The real script in its own process. Anything it printed to stdout would break the protocol.

    It inherits the test environment, so it uses the test database and has no provider or key.
    """
    transport = PythonStdioTransport(BACKEND / "mcp_server.py", env=dict(os.environ))

    async def run() -> tuple[set[str], Any]:
        # Generous, because starting Python on a busy machine is slow
        async with Client(transport, timeout=90) as client:
            tools = {tool.name for tool in await client.list_tools()}
            return tools, await client.call_tool("log_quick_entry", {"text": "drank 500ml water"})

    tools, result = asyncio.run(run())
    assert tools == READS | WRITES
    assert "500" in result.content[0].text
    assert [row.amount_ml for row in store.all(WaterLog)] == [500]


def test_log_quick_entry(server: Any, api: Api, store: Store) -> None:
    said = quick_entry(server, "drank 500ml water")
    assert "500" in said
    assert store.count(WaterLog) == 1
    assert api.today()["water"]["progress"]["value"] == 500


def test_a_miss_explains_itself_and_stores_nothing(server: Any, store: Store) -> None:
    said = quick_entry(server, "asdf qwerty")
    assert said.strip()
    assert "Traceback" not in said
    assert store.count(WaterLog) == 0
