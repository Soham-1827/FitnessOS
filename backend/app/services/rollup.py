"""Rebuild daily_metrics from health_records.

Two kinds of sleep and activity records exist. A sample has a real start and end. A day total, such
as "7.5 h" typed by hand or one day from an iOS Shortcut, has no duration: it is stored with
start_at = end_at at noon UTC of the day it names, and its local_date never moves.
"""

from collections.abc import Iterable
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import ARRAY, Date, bindparam, text
from sqlalchemy.orm import Session

# A stage of the same night can start on the day before, so sleep is regrouped with this margin.
SLEEP_MARGIN = timedelta(days=2)

REGROUP_SLEEP = text(
    """
    WITH ordered AS (
        SELECT id, source_name, local_date, start_at, end_at,
               max(end_at) OVER (
                   PARTITION BY source_name ORDER BY start_at, id
                   ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
               ) AS covered_until
        FROM health_records
        WHERE metric = 'sleep' AND end_at > start_at
          AND start_at < :until AND end_at > :since
    ), numbered AS (
        SELECT *, count(*) FILTER (
                   WHERE covered_until IS NULL
                      OR start_at - covered_until >= interval '2 hours'
               ) OVER (PARTITION BY source_name ORDER BY start_at, id) AS session
        FROM ordered
    ), credited AS (
        SELECT id, local_date AS old_date, (session_end AT TIME ZONE :tz)::date AS new_date
        FROM (
            SELECT *, max(end_at) OVER (PARTITION BY source_name, session) AS session_end
            FROM numbered
        ) whole
        -- A session this close to the edge may continue past it, so its real end is unknown here.
        WHERE session_end <= CAST(:until AS timestamptz) - interval '2 hours'
    ), moved AS (
        UPDATE health_records r SET local_date = c.new_date
        FROM credited c WHERE r.id = c.id AND c.old_date <> c.new_date
        RETURNING c.old_date, c.new_date
    )
    SELECT old_date FROM moved UNION SELECT new_date FROM moved
    """
)

# Additive metrics: total per source, then the largest source, because an iPhone and a Watch both
# count the same walk. A sleep entry typed by hand is a correction, so the latest one wins outright.
ROLL_UP = """
    WITH picked AS (
        SELECT * FROM health_records WHERE {scope}
    ), totals AS (
        SELECT local_date, metric, max(total) AS value
        FROM (
            SELECT local_date, metric, source_name, sum(value) AS total
            FROM picked WHERE metric IN ('steps', 'active_calories')
            GROUP BY local_date, metric, source_name
        ) per_source GROUP BY local_date, metric
    ), means AS (
        SELECT local_date, metric, avg(value) AS value
        FROM picked WHERE metric IN ('resting_heart_rate', 'hrv') GROUP BY local_date, metric
    ), weights AS (
        SELECT DISTINCT ON (local_date) local_date, value
        FROM picked WHERE metric = 'weight'
        -- A day total carries no time of day, so any timed reading is the better one.
        ORDER BY local_date, (end_at = (local_date + time '12:00') AT TIME ZONE 'UTC'),
                 end_at DESC, id DESC
    ), sleep_steps AS (
        SELECT local_date, source_name, start_at, end_at, value,
               max(end_at) OVER (
                   PARTITION BY local_date, source_name, (end_at > start_at)
                   ORDER BY start_at, id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
               ) AS covered_until
        FROM picked WHERE metric = 'sleep' AND source NOT IN ('manual', 'quick_add')
    ), measured_sleep AS (
        SELECT local_date, max(hours) AS value
        FROM (
            SELECT local_date, source_name, sum(
                CASE WHEN end_at = start_at THEN value
                     ELSE greatest(0, extract(
                         epoch FROM end_at - greatest(start_at, coalesce(covered_until, start_at))
                     )) / 3600.0 END
            ) AS hours
            FROM sleep_steps GROUP BY local_date, source_name
        ) per_source GROUP BY local_date
    ), typed_sleep AS (
        SELECT DISTINCT ON (local_date) local_date, value
        FROM picked WHERE metric = 'sleep' AND source IN ('manual', 'quick_add')
        ORDER BY local_date, id DESC
    )
    INSERT INTO daily_metrics
        (date, steps, active_calories, resting_heart_rate, hrv, sleep_hours, weight_kg)
    SELECT d.local_date,
           (SELECT round(value)::int FROM totals t
             WHERE t.local_date = d.local_date AND metric = 'steps'),
           (SELECT value FROM totals t
             WHERE t.local_date = d.local_date AND metric = 'active_calories'),
           (SELECT value FROM means m
             WHERE m.local_date = d.local_date AND metric = 'resting_heart_rate'),
           (SELECT value FROM means m WHERE m.local_date = d.local_date AND metric = 'hrv'),
           coalesce((SELECT value FROM typed_sleep s WHERE s.local_date = d.local_date),
                    (SELECT least(value, 24) FROM measured_sleep s
                      WHERE s.local_date = d.local_date)),
           (SELECT value FROM weights w WHERE w.local_date = d.local_date)
    FROM (SELECT DISTINCT local_date FROM picked) d
    ON CONFLICT (date) DO UPDATE SET
        steps = excluded.steps, active_calories = excluded.active_calories,
        resting_heart_rate = excluded.resting_heart_rate, hrv = excluded.hrv,
        sleep_hours = excluded.sleep_hours, weight_kg = excluded.weight_kg, updated_at = now()
"""

DAYS = bindparam("days", type_=ARRAY(Date))

# Held until commit, so a phone sync that lands during a long import is rolled up after it.
ONE_AT_A_TIME = text("SELECT pg_advisory_xact_lock(7203415)")


def day_total_moment(day: date) -> datetime:
    return datetime.combine(day, time(12), UTC)


def rebuild_days(db: Session, days: Iterable[date], tz: str) -> None:
    """Recompute these days, and any day whose sleep moves because of them."""
    changed = set(days)
    if not changed:
        return
    db.flush()
    db.execute(ONE_AT_A_TIME)
    since = datetime.combine(min(changed), time.min, UTC) - SLEEP_MARGIN
    until = datetime.combine(max(changed), time.max, UTC) + SLEEP_MARGIN
    moved = db.execute(REGROUP_SLEEP, {"since": since, "until": until, "tz": tz}).scalars()
    affected = {"days": sorted(changed | set(moved))}
    db.execute(text("DELETE FROM daily_metrics WHERE date = ANY(:days)").bindparams(DAYS), affected)
    db.execute(text(ROLL_UP.format(scope="local_date = ANY(:days)")).bindparams(DAYS), affected)
    db.expire_all()


def rebuild_all(db: Session, tz: str) -> None:
    db.flush()
    db.execute(ONE_AT_A_TIME)
    always = {
        "since": datetime(1900, 1, 1, tzinfo=UTC),
        "until": datetime(9999, 1, 1, tzinfo=UTC),
        "tz": tz,
    }
    db.execute(REGROUP_SLEEP, always)
    db.execute(text("DELETE FROM daily_metrics"))
    db.execute(text(ROLL_UP.format(scope="true")))
    db.expire_all()


REDATE_SAMPLES = text(
    """
    UPDATE health_records SET local_date = (start_at AT TIME ZONE :tz)::date
    WHERE local_date <> (start_at AT TIME ZONE :tz)::date
      AND NOT (start_at = end_at
               AND start_at = (local_date + time '12:00') AT TIME ZONE 'UTC')
    """
)


def move_to_timezone(db: Session, tz: str) -> None:
    """Re-date every sample after the user changes timezone. Day totals keep the day they name."""
    db.flush()
    db.execute(REDATE_SAMPLES, {"tz": tz})
    rebuild_all(db, tz)
