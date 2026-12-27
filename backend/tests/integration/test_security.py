"""The network boundary: who may call what, and from where."""

import json
from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app import security
from app.models import HealthRecord, IngestBatch, WaterLog
from app.services import logs
from tests.support.api import Api, check_error, check_ok
from tests.support.store import Store

MakeClient = Callable[..., TestClient]

PHONE = "192.168.1.23"
TOKEN = "correct-horse-battery"
DAY = {"date": "2026-03-17", "steps": 8000}
INGEST = "/api/ingest/health-export"


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


class TestLanClients:
    @pytest.mark.parametrize("host", [PHONE, "10.0.0.8", "8.8.8.8", "::ffff:192.168.1.5"])
    @pytest.mark.parametrize(
        ("method", "path"),
        [
            ("GET", "/api/today"),
            ("GET", "/api/health"),
            ("GET", "/api/settings"),
            ("POST", "/api/water"),
            ("DELETE", "/api/demo-data"),
            ("POST", "/api/briefing/refresh"),
            ("GET", "/api/ingest/batches"),  # reading the audit trail is not phone sync
            ("GET", "/openapi.json"),
            ("GET", "/docs"),
            ("POST", "/api/ingest"),
            ("POST", "/api/ingest/../water"),
        ],
    )
    def test_nothing_but_ingest_even_with_the_token(
        self, make_client: MakeClient, host: str, method: str, path: str
    ) -> None:
        client = make_client(host, ingest_token=TOKEN)
        response = client.request(method, path, headers=bearer(TOKEN))
        check_error(response, 403, "local_only")

    def test_ingest_with_the_token(self, make_client: MakeClient, store: Store) -> None:
        client = make_client(PHONE, ingest_token=TOKEN)
        data = check_ok(client.post(INGEST, json=DAY, headers=bearer(TOKEN)))["data"]
        assert data["inserted"] == 1
        assert store.count(HealthRecord) == 1

    @pytest.mark.parametrize(
        "headers",
        [
            pytest.param({}, id="none"),
            pytest.param(bearer("wrong"), id="wrong"),
            pytest.param(bearer(""), id="empty"),
            pytest.param(bearer(TOKEN.upper()), id="other case"),
            pytest.param(bearer(TOKEN + "x"), id="longer"),
            pytest.param(bearer(TOKEN[:-1]), id="shorter"),
            pytest.param({"Authorization": f"Basic {TOKEN}"}, id="other scheme"),
            pytest.param({"Authorization": TOKEN}, id="no scheme"),
            pytest.param({"X-Token": TOKEN}, id="other header"),
            pytest.param({"Authorization": b"Bearer caf\xe9"}, id="not ascii"),
        ],
    )
    def test_bad_tokens(
        self, make_client: MakeClient, store: Store, headers: dict[str, str]
    ) -> None:
        client = make_client(PHONE, ingest_token=TOKEN)
        check_error(client.post(INGEST, json=DAY, headers=headers), 401, "bad_token")
        assert store.count(IngestBatch) == 0

    @pytest.mark.parametrize("headers", [{}, bearer(""), bearer("None"), bearer("null")])
    def test_no_token_configured_means_no_lan_access(
        self, make_client: MakeClient, headers: dict[str, str]
    ) -> None:
        client = make_client(PHONE)
        check_error(client.post(INGEST, json=DAY, headers=headers), 401, "bad_token")

    def test_a_forwarded_header_does_not_make_a_client_local(self, make_client: MakeClient) -> None:
        client = make_client(PHONE)
        headers = {"X-Forwarded-For": "127.0.0.1", "X-Real-IP": "127.0.0.1", "Forwarded": "for=::1"}
        check_error(client.get("/api/today", headers=headers), 403, "local_only")

    def test_this_machine_needs_no_token(self, make_client: MakeClient) -> None:
        for host in ("127.0.0.1", "::1"):
            client = make_client(host, ingest_token=TOKEN)
            check_ok(client.post(INGEST, json=DAY))


class TestOrigin:
    @pytest.mark.parametrize(
        "origin",
        [
            "https://evil.test",
            "http://localhost:3001",
            "https://localhost:3000",
            "http://localhost:3000.evil.test",
            "null",
        ],
    )
    @pytest.mark.parametrize(
        ("method", "path"),
        [("POST", "/api/water"), ("PUT", "/api/plan"), ("DELETE", "/api/demo-data")],
    )
    def test_writes_from_another_site_are_refused(
        self, client: TestClient, store: Store, method: str, path: str, origin: str
    ) -> None:
        body = {"amount_ml": 250}
        response = client.request(method, path, json=body, headers={"Origin": origin})
        check_error(response, 403, "bad_origin")
        assert store.count(WaterLog) == 0

    @pytest.mark.parametrize("origin", ["http://localhost:3000", "http://127.0.0.1:3000", None])
    def test_the_app_and_scripts_may_write(self, client: TestClient, origin: str | None) -> None:
        headers = {"Origin": origin} if origin else {}
        response = client.post("/api/water", json={"amount_ml": 250}, headers=headers)
        check_ok(response, 201)
        assert response.headers.get("access-control-allow-origin") == origin

    def test_another_site_cannot_read_a_response(self, client: TestClient) -> None:
        response = client.get("/api/settings", headers={"Origin": "https://evil.test"})
        assert "access-control-allow-origin" not in response.headers

    @pytest.mark.parametrize("method", ["GET", "POST", "PUT", "DELETE"])
    def test_preflight(self, client: TestClient, method: str) -> None:
        headers = {
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": "content-type",
        }
        response = client.options("/api/water", headers=headers)
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
        evil = client.options("/api/water", headers={**headers, "Origin": "https://evil.test"})
        assert "access-control-allow-origin" not in evil.headers

    def test_a_form_post_from_another_site_is_refused(self, client: TestClient) -> None:
        # A plain HTML form sends no preflight, so only the Origin check stands in the way
        response = client.post(
            "/api/ingest/xml",
            files={"file": ("export.xml", b"<HealthData/>")},
            headers={"Origin": "https://evil.test"},
        )
        check_error(response, 403, "bad_origin")


class TestHost:
    @pytest.mark.parametrize("url", ["http://evil.test", "http://192.168.1.10:8000"])
    def test_unknown_names_are_refused(self, make_client: MakeClient, url: str) -> None:
        # DNS rebinding: evil.test resolves to 127.0.0.1, so the client looks local
        response = make_client(base_url=url).get("/api/settings")
        assert response.status_code == 400
        assert "calorie" not in response.text

    @pytest.mark.parametrize("url", ["http://localhost:8000", "http://127.0.0.1:8000"])
    def test_local_names(self, make_client: MakeClient, url: str) -> None:
        check_ok(make_client(base_url=url).get("/api/health"))

    def test_a_configured_name(self, make_client: MakeClient) -> None:
        client = make_client(
            PHONE, "http://192.168.1.10:8000", ingest_token=TOKEN, allowed_hosts="192.168.1.10"
        )
        check_ok(client.post(INGEST, json=DAY, headers=bearer(TOKEN)))


class TestReadsFromOtherSites:
    @pytest.mark.parametrize(
        "headers",
        [
            {"Origin": "https://evil.test"},
            {"Origin": "null"},
            {"Origin": "http://localhost:3000.evil.test"},
            {"Sec-Fetch-Site": "cross-site"},
        ],
    )
    def test_are_refused(self, client: TestClient, headers: dict[str, str]) -> None:
        check_error(client.get("/api/today", headers=headers), 403, "bad_origin")

    @pytest.mark.parametrize("site", ["same-origin", "same-site", "none"])
    def test_the_users_own_are_not(self, client: TestClient, site: str) -> None:
        check_ok(client.get("/api/today", headers={"Sec-Fetch-Site": site}))


class TestRateLimits:
    def test_briefing_refresh(self, client: TestClient) -> None:
        for _ in range(6):
            assert client.post("/api/briefing/refresh").status_code != 429
        check_error(client.post("/api/briefing/refresh"), 429, "rate_limited")
        check_ok(client.get("/api/health"))  # other paths have their own budget

    def test_ingest(self, client: TestClient) -> None:
        for _ in range(60):
            assert client.post(INGEST, json={}).status_code != 429
        check_error(client.post(INGEST, json=DAY), 429, "rate_limited")

    def test_another_website_cannot_use_up_the_users_allowance(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # It shares this computer's address with the real frontend. The real limits, 300 and 1200,
        # would take longer than the window they are counted in on a slow machine
        monkeypatch.setattr(security, "limit_for", lambda method, path: (method, 2))
        embedded = {"Sec-Fetch-Site": "cross-site"}  # an <img> sends no Origin
        for _ in range(5):
            foreign = {"Origin": "https://evil.test"}
            response = client.post("/api/water", json={"amount_ml": 250}, headers=foreign)
            check_error(response, 403, "bad_origin")
            check_error(client.get("/api/health", headers=embedded), 403, "bad_origin")
        own = {"Origin": "http://localhost:3000", "Sec-Fetch-Site": "same-site"}
        for _ in range(2):
            check_ok(client.get("/api/health", headers=own))
            check_ok(client.post("/api/water", json={"amount_ml": 250}, headers=own), 201)
        check_error(client.get("/api/health", headers=own), 429, "rate_limited")

    def test_guessing_tokens_is_limited_too(self, make_client: MakeClient) -> None:
        client = make_client(PHONE, ingest_token=TOKEN)
        for attempt in range(60):
            response = client.post(INGEST, json=DAY, headers=bearer(f"guess-{attempt}"))
            check_error(response, 401, "bad_token")
        # Even the right token now has to wait
        response = client.post(INGEST, json=DAY, headers=bearer(TOKEN))
        check_error(response, 429, "rate_limited")


class TestBodySize:
    LIMIT = 2_000

    def body(self, size: int) -> bytes:
        empty = json.dumps({**DAY, "padding": ""}).encode()
        return json.dumps({**DAY, "padding": "x" * (size - len(empty))}).encode()

    def test_json_over_the_limit(self, make_client: MakeClient, store: Store) -> None:
        client = make_client(max_json_body_bytes=self.LIMIT)
        headers = {"Content-Type": "application/json"}
        check_ok(client.post(INGEST, content=self.body(self.LIMIT), headers=headers))
        before = store.count(IngestBatch)
        response = client.post(INGEST, content=self.body(self.LIMIT + 1), headers=headers)
        check_error(response, 413)
        assert store.count(IngestBatch) == before

    def test_chunked_body_without_a_length(self, make_client: MakeClient, store: Store) -> None:
        client = make_client(max_json_body_bytes=self.LIMIT)
        body = self.body(self.LIMIT * 5)
        sent = 0

        def chunks() -> Iterator[bytes]:
            nonlocal sent
            for start in range(0, len(body), 500):
                sent += 500
                yield body[start : start + 500]

        headers = {"Content-Type": "application/json"}
        response = client.post(INGEST, content=chunks(), headers=headers)
        assert "content-length" not in response.request.headers
        check_error(response, 413)
        assert store.count(HealthRecord) == 0

    def test_a_small_chunked_body_is_fine(self, make_client: MakeClient) -> None:
        client = make_client(max_json_body_bytes=self.LIMIT)
        chunks = iter([b'{"date": "2026-03-17",', b' "steps": 8000}'])
        response = client.post(INGEST, content=chunks, headers={"Content-Type": "application/json"})
        assert check_ok(response)["data"]["inserted"] == 1

    def test_the_limit_covers_every_json_route(self, make_client: MakeClient) -> None:
        client = make_client(max_json_body_bytes=self.LIMIT)
        meal = {"description": "Soup", "calories": 200, "padding": "x" * self.LIMIT}
        check_error(client.post("/api/meals", json=meal), 413)

    def test_an_upload_over_its_limit(self, make_client: MakeClient, store: Store) -> None:
        client = make_client(max_xml_upload_bytes=self.LIMIT)
        content = b"<HealthData>" + b" " * (self.LIMIT * 3) + b"</HealthData>"
        response = client.post("/api/ingest/xml", files={"file": ("export.xml", content)})
        check_error(response, 413)
        assert store.count(HealthRecord) == 0

    def test_an_upload_may_be_larger_than_the_json_limit(self, make_client: MakeClient) -> None:
        client = make_client(max_json_body_bytes=self.LIMIT, max_xml_upload_bytes=self.LIMIT * 50)
        content = b"<HealthData>" + b" " * (self.LIMIT * 3) + b"</HealthData>"
        response = client.post("/api/ingest/xml", files={"file": ("export.xml", content)})
        assert response.status_code != 413


class TestCrashes:
    SECRET = "hunter2 at /home/someone/app.py"

    @pytest.fixture
    def broken(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def crash(*_: object) -> None:
            raise RuntimeError(self.SECRET)

        monkeypatch.setattr(logs, "add_water", crash)

    @pytest.mark.usefixtures("broken")
    def test_a_crash_is_readable_by_the_app_and_says_nothing(self, client: TestClient) -> None:
        origin = "http://localhost:3000"
        response = client.post("/api/water", json={"amount_ml": 1}, headers={"Origin": origin})
        check_error(response, 500, "internal_error")
        assert response.headers["access-control-allow-origin"] == origin
        assert "hunter2" not in response.text
        assert "/home" not in response.text
        assert "RuntimeError" not in response.text

    def test_a_failing_commit_is_an_error_not_a_201(
        self, api: Api, store: Store, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def fail(_: Session) -> None:
            raise RuntimeError("disk full")

        with monkeypatch.context() as patch:
            patch.setattr(Session, "commit", fail)
            api.error("POST", "/api/water", 500, "internal_error", json={"amount_ml": 250})
        assert store.count(WaterLog) == 0
        api.post("/api/water", {"amount_ml": 250})  # the connection is still usable
        assert store.count(WaterLog) == 1
