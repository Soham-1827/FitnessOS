"""Thin wrapper over TestClient that checks the response envelope on every call."""

from typing import Any

import httpx
from fastapi.testclient import TestClient

INTERNALS = (
    "Traceback",
    "sqlalchemy",
    "psycopg",
    "site-packages",
    "SELECT ",
    "INSERT ",
    "health_records",
    "/app/",
    "NotImplementedError",
    "Exception",
)


def check_error(response: httpx.Response, status: int, code: str | None = None) -> dict[str, Any]:
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"success", "data", "error", "meta"}, body
    assert body["success"] is False
    assert body["data"] is None
    assert body["meta"] is None
    assert set(body["error"]) == {"code", "message", "hints"}
    assert body["error"]["message"].strip()
    leaked = [word for word in INTERNALS if word.lower() in response.text.lower()]
    assert not leaked, f"error exposes internals {leaked}: {response.text}"
    if code is not None:
        assert body["error"]["code"] == code, body
    return body["error"]


def check_ok(response: httpx.Response, status: int = 200) -> dict[str, Any]:
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"success", "data", "error", "meta"}, body
    assert body["success"] is True
    assert body["error"] is None
    return body


class Api:
    """`get`, `post`, ... return the `data` part and fail the test on anything but success."""

    def __init__(self, http: TestClient) -> None:
        self.http = http

    def get(self, path: str, **params: Any) -> Any:
        return check_ok(self.http.get(path, params=params))["data"]

    def get_page(self, path: str, **params: Any) -> tuple[Any, dict[str, int]]:
        body = check_ok(self.http.get(path, params=params))
        return body["data"], body["meta"]

    def post(self, path: str, json: Any = None, status: int = 201, **kwargs: Any) -> Any:
        return check_ok(self.http.post(path, json=json, **kwargs), status)["data"]

    def put(self, path: str, json: Any) -> Any:
        return check_ok(self.http.put(path, json=json))["data"]

    def delete(self, path: str) -> Any:
        return check_ok(self.http.delete(path))["data"]

    def error(
        self, method: str, path: str, status: int, code: str | None = None, **kwargs: Any
    ) -> dict[str, Any]:
        return check_error(self.http.request(method, path, **kwargs), status, code)

    def today(self, day: str | None = None) -> dict[str, Any]:
        return self.get("/api/today", **({"day": day} if day else {}))

    def add(self, text: str) -> dict[str, Any]:
        return self.post("/api/quick-add", {"text": text})

    def ingest(self, body: dict[str, Any]) -> dict[str, Any]:
        return self.post("/api/ingest/health-export", body, status=200)

    def upload(self, content: bytes, name: str = "export.xml") -> httpx.Response:
        return self.http.post("/api/ingest/xml", files={"file": (name, content)})

    def import_xml(self, content: bytes, name: str = "export.xml") -> dict[str, Any]:
        return check_ok(self.upload(content, name))["data"]
