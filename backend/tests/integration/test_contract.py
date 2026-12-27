"""The API as a whole: every operation is reachable, and none can be crashed with odd input."""

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app
from scripts import export_openapi
from tests.support.api import Api, check_error, check_ok

CONTRACT = json.loads((Path(__file__).parents[2] / "openapi.json").read_text())

EVENT = {"title": "Exam", "kind": "exam", "starts_at": "2026-03-20T09:00:00Z"}
MEAL = {"description": "Soup", "calories": 200}
SET = {"exercise": "Squat", "reps": 5, "weight_kg": 100}
CHECKIN = {"energy": 3, "soreness": 3, "adherence": 3}
XML = {"file": ("export.xml", b'<?xml version="1.0"?><HealthData locale="en_US"></HealthData>')}

Step = Callable[[Api], Any]

# One successful call per operation id in openapi.json.
OPERATIONS: dict[str, Step] = {
    "health": lambda a: a.get("/api/health"),
    "today": lambda a: a.today(),
    "refresh_briefing": lambda a: a.post("/api/briefing/refresh", status=200),
    "trends": lambda a: a.get("/api/trends"),
    "add_water": lambda a: a.post("/api/water", {"amount_ml": 250}),
    "delete_water": lambda a: a.delete(
        f"/api/water/{a.post('/api/water', {'amount_ml': 1})['id']}"
    ),
    "add_meal": lambda a: a.post("/api/meals", MEAL),
    "delete_meal": lambda a: a.delete(f"/api/meals/{a.post('/api/meals', MEAL)['id']}"),
    "save_checkin": lambda a: a.put("/api/checkins/2026-03-18", CHECKIN),
    "preview_quick_add": lambda a: a.post(
        "/api/quick-add/preview", {"text": "drank 500ml water"}, status=200
    ),
    "save_quick_add": lambda a: a.add("drank 500ml water"),
    "undo_quick_add": lambda a: a.post(
        "/api/quick-add/undo", a.add("drank 500ml water")["ref"], status=200
    ),
    "gym_summary": lambda a: a.get("/api/gym/summary"),
    "list_workouts": lambda a: a.get("/api/workouts"),
    "create_workout": lambda a: a.post("/api/workouts", {"name": "Legs", "sets": [SET]}),
    "get_workout": lambda a: a.get(
        f"/api/workouts/{a.post('/api/workouts', {'name': 'Legs'})['id']}"
    ),
    "add_sets": lambda a: a.post(
        f"/api/workouts/{a.post('/api/workouts', {'name': 'Legs'})['id']}/sets", {"sets": [SET]}
    ),
    "delete_workout": lambda a: a.delete(
        f"/api/workouts/{a.post('/api/workouts', {'name': 'Legs'})['id']}"
    ),
    "delete_set": lambda a: a.delete(f"/api/sets/{first_set(a)['id']}"),
    "list_exercises": lambda a: a.get("/api/exercises"),
    "exercise_progress": lambda a: a.get(f"/api/exercises/{first_exercise(a)}/progress"),
    "get_plan": lambda a: a.get("/api/plan"),
    "save_plan": lambda a: a.put("/api/plan", a.get("/api/plan")),
    "list_events": lambda a: a.get("/api/events"),
    "create_event": lambda a: a.post("/api/events", EVENT),
    "update_event": lambda a: a.put(f"/api/events/{a.post('/api/events', EVENT)['id']}", EVENT),
    "delete_event": lambda a: a.delete(f"/api/events/{a.post('/api/events', EVENT)['id']}"),
    "get_settings": lambda a: a.get("/api/settings"),
    "update_settings": lambda a: a.put("/api/settings", a.get("/api/settings")),
    "clear_demo_data": lambda a: a.delete("/api/demo-data"),
    "ingest_health_export": lambda a: a.ingest({"date": "2026-03-17", "steps": 1}),
    "ingest_xml": lambda a: a.post("/api/ingest/xml", status=200, files=XML),
    "list_batches": lambda a: a.get("/api/ingest/batches"),
}


def first_set(api: Api) -> dict[str, Any]:
    saved = api.post("/api/workouts", {"name": "Legs", "sets": [SET]})
    return saved["exercises"][0]["sets"][0]


def first_exercise(api: Api) -> int:
    api.post("/api/workouts", {"name": "Legs", "sets": [SET]})
    return api.get("/api/exercises")[0]["id"]


def operations() -> dict[str, tuple[str, str, dict[str, Any]]]:
    return {
        spec["operationId"]: (method, path, spec)
        for path, methods in CONTRACT["paths"].items()
        for method, spec in methods.items()
    }


def test_the_contract_file_is_up_to_date(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["export_openapi", "--check"])
    assert export_openapi.main() == 0
    assert app.openapi() == CONTRACT


def test_every_operation_has_a_call_here() -> None:
    assert set(OPERATIONS) == set(operations())


@pytest.mark.parametrize("name", sorted(OPERATIONS))
def test_operation_succeeds_with_its_documented_status(name: str, api: Api) -> None:
    # `Api` checks the envelope and the status on every call it makes
    assert OPERATIONS[name](api) is not None
    documented = [s for s in operations()[name][2]["responses"] if s.startswith("2")]
    assert documented == ["201" if name in CREATES else "200"]


CREATES = {"add_water", "add_meal", "save_quick_add", "create_workout", "add_sets", "create_event"}

WITH_ID = {
    name: (method, path) for name, (method, path, _) in operations().items() if "_id}" in path
}
BODIES: dict[str, Any] = {"update_event": EVENT, "add_sets": {"sets": [SET]}}


@pytest.mark.parametrize("name", sorted(WITH_ID))
@pytest.mark.parametrize(
    "bad_id",
    [
        pytest.param("0", id="zero"),
        pytest.param("-1", id="negative"),
        pytest.param("2147483648", id="one past a 32-bit integer"),
        pytest.param("9" * 30, id="huge"),
    ],
)
def test_ids_that_cannot_exist_are_not_found(name: str, bad_id: str, client: TestClient) -> None:
    method, path = WITH_ID[name]
    url = path[: path.index("{")] + bad_id + path[path.index("}") + 1 :]
    response = client.request(method, url, json=BODIES.get(name))
    assert response.status_code in {404, 422}, response.text
    check_error(response, response.status_code)


@pytest.mark.parametrize("name", sorted(WITH_ID))
def test_an_id_must_be_a_number(name: str, client: TestClient) -> None:
    method, path = WITH_ID[name]
    url = path[: path.index("{")] + "abc" + path[path.index("}") + 1 :]
    check_error(client.request(method, url, json=BODIES.get(name)), 422, "invalid_input")


WITH_BODY = {
    name: (method, path.replace("{day}", "2026-03-18").replace("{event_id}", "1"))
    for name, (method, path, spec) in operations().items()
    if "requestBody" in spec
}


@pytest.mark.parametrize("name", sorted(WITH_BODY))
@pytest.mark.parametrize("raw", [b"", b"{", b"null", b"[1", b"\xff\xfe", b'"text"', b"12"])
def test_malformed_bodies(name: str, raw: bytes, client: TestClient) -> None:
    method, path = WITH_BODY[name]
    path = path.replace("{workout_id}", "1")
    response = client.request(
        method, path, content=raw, headers={"Content-Type": "application/json"}
    )
    check_error(response, response.status_code)
    assert response.status_code in {400, 422}


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/api/meals", {**MEAL, "description": "nul \x00 byte"}),
        ("/api/meals", {**MEAL, "description": "lone \ud800 surrogate"}),
        ("/api/events", {**EVENT, "title": "nul \x00 byte"}),
        ("/api/events", {**EVENT, "notes": "nul \x00 byte"}),
        ("/api/workouts", {"name": "nul \x00 byte"}),
        ("/api/workouts", {"name": "Legs", "sets": [{**SET, "exercise": "nul \x00 byte"}]}),
        ("/api/quick-add", {"text": "ate nul \x00 byte 200 cal"}),
        ("/api/quick-add/preview", {"text": "\x00"}),
        ("/api/water", {"amount_ml": 1, "logged_at": "0001-01-01T00:00:00+14:00"}),
        ("/api/water", {"amount_ml": 1, "logged_at": "9999-12-31T23:59:59-12:00"}),
        ("/api/events", {**EVENT, "starts_at": "9999-12-31T23:59:59-12:00"}),
        ("/api/events", {**EVENT, "starts_at": "0001-01-01T00:00:00+14:00"}),
        ("/api/ingest/health-export", {"date": "0001-01-01", "steps": 5}),
        ("/api/ingest/health-export", {"date": "9999-12-31", "steps": 5, "sleep_hours": 7}),
    ],
)
def test_extreme_values_neither_crash_nor_poison_later_reads(
    path: str, body: dict[str, Any], client: TestClient, api: Api
) -> None:
    raw = json.dumps(body).encode()
    response = client.post(path, content=raw, headers={"Content-Type": "application/json"})
    assert response.status_code < 500, response.text
    if response.status_code >= 400:
        check_error(response, response.status_code)
    api.today()
    api.get("/api/trends", days=365)
    api.get("/api/events", scope="all")
    api.get("/api/workouts")


@pytest.mark.parametrize("number", ["NaN", "Infinity", "-Infinity", "1e999"])
@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/api/meals", '{"description": "Soup", "calories": 200, "protein_g": %s}'),
        ("/api/workouts", '{"name": "Legs", "duration_min": %s}'),
        (
            "/api/workouts",
            '{"name": "L", "sets": [{"exercise": "Row", "reps": 5, "weight_kg": %s}]}',
        ),
        ("/api/ingest/health-export", '{"date": "2026-03-17", "hrv": %s}'),
        ("/api/ingest/health-export", '{"date": "2026-03-17", "weight_kg": %s}'),
    ],
)
def test_numbers_that_are_not_finite(path: str, body: str, number: str, client: TestClient) -> None:
    raw = (body % number).encode()
    response = client.post(path, content=raw, headers={"Content-Type": "application/json"})
    check_error(response, 422, "invalid_input")


@pytest.mark.parametrize("day", ["0001-01-01", "9999-12-31", "1970-01-01", "2026-12-31"])
def test_any_day_can_be_opened(day: str, client: TestClient) -> None:
    response = client.get("/api/today", params={"day": day})
    assert response.status_code < 500, response.text
    if response.status_code == 200:
        assert check_ok(response)["data"]["date"] == day
    else:
        check_error(response, response.status_code)


def test_validation_hints_read_like_sentences(api: Api) -> None:
    body = {**EVENT, "ends_at": "2026-03-19T09:00:00Z"}
    error = api.error("POST", "/api/events", 422, "invalid_input", json=body)
    assert error["hints"] == ["The event cannot end before it starts."]


def test_unknown_routes_and_methods_use_the_envelope(client: TestClient) -> None:
    check_error(client.get("/api/nope"), 404)
    check_error(client.patch("/api/settings"), 405)
