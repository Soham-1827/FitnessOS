"""A day is a calendar day in the user's timezone, including the 23 and 25 hour ones."""

from datetime import datetime

import pytest

from tests.support.api import Api
from tests.support.arrange import named, use_timezone
from tests.support.clock import NEW_YORK, Clock, local


def water_at(api: Api, moment: datetime, amount: int) -> None:
    api.post("/api/water", {"amount_ml": amount, "logged_at": moment.isoformat()})


def water_on(api: Api, day: str) -> list[int]:
    return sorted(log["amount_ml"] for log in api.today(day)["water"]["logs"])


def test_one_minute_either_side_of_midnight(api: Api, clock: Clock) -> None:
    clock.set(local("2026-03-19 12:00"))
    water_at(api, local("2026-03-17 23:59"), 1)
    water_at(api, local("2026-03-18 00:01"), 2)
    water_at(api, local("2026-03-18 23:59"), 3)
    water_at(api, local("2026-03-19 00:01"), 4)
    assert water_on(api, "2026-03-17") == [1]
    assert water_on(api, "2026-03-18") == [2, 3]
    assert water_on(api, "2026-03-19") == [4]


def test_midnight_itself_belongs_to_the_new_day(api: Api, clock: Clock) -> None:
    clock.set(local("2026-03-19 12:00"))
    water_at(api, local("2026-03-18 00:00"), 1)
    water_at(api, local("2026-03-19 00:00"), 2)
    assert water_on(api, "2026-03-18") == [1]
    assert water_on(api, "2026-03-19") == [2]


def test_today_rolls_over_at_local_midnight(api: Api, clock: Clock) -> None:
    clock.set(local("2026-03-18 23:59"))
    api.post("/api/water", {"amount_ml": 250})
    assert api.today()["date"] == "2026-03-18"
    assert api.today()["water"]["progress"]["value"] == 250
    clock.set(local("2026-03-19 00:01"))
    assert api.today()["date"] == "2026-03-19"
    assert api.today()["water"]["progress"]["value"] == 0


def test_meals_follow_the_same_boundary(api: Api, clock: Clock) -> None:
    clock.set(local("2026-03-19 12:00"))
    for text, calories in (("2026-03-18 23:59", 100), ("2026-03-19 00:01", 200)):
        when = local(text).isoformat()
        api.post("/api/meals", {"description": "Snack", "calories": calories, "logged_at": when})
    assert api.today("2026-03-18")["nutrition"]["calories"]["value"] == 100
    assert api.today("2026-03-19")["nutrition"]["calories"]["value"] == 200


@pytest.mark.parametrize(
    ("day", "after"),
    [
        pytest.param("2026-03-08", "2026-03-09", id="23 hours, clocks go forward"),
        pytest.param("2026-11-01", "2026-11-02", id="25 hours, clocks go back"),
    ],
)
def test_daylight_saving_days(api: Api, clock: Clock, day: str, after: str) -> None:
    use_timezone(api, NEW_YORK)
    clock.set(local(f"{after} 12:00", NEW_YORK))
    water_at(api, local(f"{day} 00:30", NEW_YORK), 1)
    water_at(api, local(f"{day} 23:30", NEW_YORK), 2)
    # A day taken as 24 hours would put this on the short day and lose the 23:30 log of the long one
    water_at(api, local(f"{after} 00:30", NEW_YORK), 3)
    assert water_on(api, day) == [1, 2]
    assert water_on(api, after) == [3]
    points = named(api.get("/api/trends", days=7)["series"], "water_ml")["points"]
    assert [p["value"] for p in points[-2:]] == [3, 3]  # 1 + 2 on the day, 3 the day after


def test_the_repeated_hour_is_one_day(api: Api, clock: Clock) -> None:
    use_timezone(api, NEW_YORK)
    clock.set(local("2026-11-02 12:00", NEW_YORK))
    water_at(api, datetime.fromisoformat("2026-11-01T01:30:00-04:00"), 1)
    water_at(api, datetime.fromisoformat("2026-11-01T01:30:00-05:00"), 2)  # an hour later
    assert water_on(api, "2026-11-01") == [1, 2]


def test_changing_timezone_moves_logs_to_their_new_day(api: Api, clock: Clock) -> None:
    clock.set(local("2026-03-18 12:00"))
    water_at(api, local("2026-03-18 02:00"), 250)  # 16:30 on the 17th in New York
    assert water_on(api, "2026-03-18") == [250]
    use_timezone(api, NEW_YORK)
    assert water_on(api, "2026-03-17") == [250]
    assert water_on(api, "2026-03-18") == []


def test_ingested_records_follow_the_user_timezone(api: Api, clock: Clock) -> None:
    use_timezone(api, NEW_YORK)
    clock.set(local("2026-03-18 12:00", NEW_YORK))
    # 05:00 in Kolkata on the 18th is 19:30 in New York on the 17th
    point = {"date": "2026-03-18 05:00:00 +0530", "qty": 700}
    metric = {"name": "step_count", "units": "count", "data": [point]}
    api.ingest({"data": {"metrics": [metric]}})
    steps = named(api.get("/api/trends", days=7)["series"], "steps")
    assert [p["date"] for p in steps["points"] if p["value"]] == ["2026-03-17"]
