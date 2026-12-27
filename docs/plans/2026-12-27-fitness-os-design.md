# Fitness OS: design

Status: accepted, 2026-12-27. This is the reference for *why*. `HANDOVER.md` tracks *where we are*.

## Goal

A local-first, single-user fitness dashboard. It ingests Apple Watch data, makes logging take
seconds, and gives one concrete recommendation each morning based on readiness and what is on
the calendar in the next 48 hours.

## Principles

1. **Python does the maths, the LLM does the wording.** Every number is computed by pure functions
   in `app/analytics`. The LLM receives a compact JSON summary and never sees raw rows. Its output is
   checked: a takeaway containing a number that is not in the summary is dropped.
2. **Works with no API key.** Rule-based takeaways are the default. An LLM is an upgrade, not a dependency.
3. **Missing is not zero.** A day without logged meals is unknown, not a 2,400 kcal deficit. Averages
   carry the number of days they are based on.
4. **Private by default.** Loopback only. The repo is public, so health exports are git-ignored.

## Architecture

```
iPhone (Health Auto Export / Shortcut) --JSON--+
Apple Health export.xml / export.zip ----------+--> /api/ingest --> health_records --rollup--> daily_metrics
                                                                                                   |
Quick-add, water, meals, sets, check-in ----------> log tables ------------------------------------+
                                                                                                   v
                              events, settings, training_plan --> app/analytics (pure) --> summary JSON
                                                                                                   |
                                                                 app/coach (LLM or rules) <--------+
                                                                                                   v
                                           Next.js (Today, Gym, Trends, Events & Goals)     MCP server
```

Layers in `backend/app`:

| Layer | Knows about | Never does |
|---|---|---|
| `api/` | HTTP, schemas | SQL, maths |
| `services/` | DB session, repositories, transactions | HTTP |
| `analytics/` | plain dataclasses and numbers | DB, clock, network |
| `coach/` | summary JSON, provider SDKs | maths, DB |
| `ingest/` | Apple formats to normalised records | HTTP |
| `parsing/` | text to structured entries | DB |

## Folder structure

```
docker-compose.yml   .env.example   README.md   HANDOVER.md
backend/
  pyproject.toml  alembic.ini  alembic/versions/
  app/  main.py config.py db.py security.py time.py
        models/ schemas/ api/ services/ analytics/ ingest/ parsing/ coach/
  scripts/  seed_demo_data.py  local_postgres.py  export_openapi.py
  mcp_server.py
  tests/  unit/ integration/
frontend/
  src/app/ (today, gym, trends, events)  src/components/  src/lib/  e2e/
docs/plans/  docs/DESIGN_SYSTEM.md
```

## Database schema

All timestamps are `timestamptz`. A "day" is a calendar day in `settings.timezone`.
Loggable tables carry `source` (`manual`, `quick_add`, `apple_health`, `demo`) so demo data can be removed cleanly.

| Table | Key columns | Notes |
|---|---|---|
| `settings` | one row (`id = 1`) | targets, resting kcal, timezone |
| `health_records` | `record_hash` unique (MD5), `metric`, `source_name`, `value`, `start_at`, `end_at`, `local_date` | raw Apple data, idempotent |
| `daily_metrics` | `date` PK, steps, active_calories, resting_heart_rate, hrv, sleep_hours, weight_kg | rollup, always rebuildable from `health_records` |
| `ingest_batches` | kind, status, seen, inserted, updated, duplicates, skipped | audit trail |
| `workouts` | `external_hash` unique nullable, kind, name, started_at, duration_min, calories, distance_km | gym and watch sessions |
| `exercises` | `name` unique (normalised), muscle_group | |
| `exercise_sets` | workout_id, exercise_id, set_index, reps, weight_kg, rpe, is_warmup | |
| `water_logs` | logged_at, amount_ml | |
| `meal_logs` | logged_at, description, calories, protein_g, carbs_g, fat_g | macros nullable |
| `events` | title, kind, starts_at, ends_at, intensity, notes | race, trip, flight, late_dinner, busy_day, exam, other |
| `training_plan` | `weekday` PK (0 = Monday), name, focus, intensity | what "today's workout" means |
| `daily_checkins` | `date` PK, energy, soreness, adherence (1 to 5), notes | |
| `briefings` | `date` PK, input_hash, summary, adjustment, takeaways, provider | cache; regenerated when `input_hash` changes |

## Ingestion decisions

**Two hash identities.** XML is an immutable log, so its hash covers every field including the value: re-import is a no-op.
Bridge apps re-send the *same* day with a *growing* total, so for JSON the hash covers metric, source and start time
and the value is upserted. Hashing the value there would count 5,000 and then 8,000 steps as 13,000.

**iPhone and Watch overlap.** Both record the same walk. Summing every record roughly doubles steps.
Additive metrics are summed per source, then the largest source wins for the day.

**Sleep** is the union of `Asleep*` intervals per source (overlaps merged, `InBed` and `Awake` excluded). Intervals less than
2 hours apart form one sleep session, and the whole session is credited to the local day it ends on. Without grouping, a stage
from 23:00 to 23:40 would land on the day before. Because a session can span two days, a rollup must read sleep records from the
neighbouring days too. **HRV and RHR** are daily means. **Weight** is the last reading of the day.
Units are converted (kJ to kcal, lb to kg).

**Failed imports** roll back their records, keep an `ingest_batches` row with status `failed`, and return an error envelope
(4xx, 413 for size).

**Large files.** `export.xml` can exceed 1 GB, so it is stream-parsed and inserted in batches. Entity declarations are refused.

## Analytics definitions

| Metric | Definition |
|---|---|
| 7-day average | mean of recorded values in the 7 days ending on the date, with `n` days used |
| 7-day delta | that average minus the average of the 7 days before it. Null if either side has fewer than 3 days |
| Energy balance | intake - (resting kcal setting + active kcal). Only on days with meals **and** active calories |
| Period end | running totals (steps, active kcal, intake, water, volume, energy balance) are averaged through yesterday, because today is unfinished. Sleep, HRV, RHR and weight are averaged through today. `latest` may be today |
| Streak | consecutive days meeting the target. An unfinished today neither extends nor breaks it |
| Volume | sum of reps x weight over working sets (warm-ups excluded) |
| e1RM | Epley: `weight x (1 + reps / 30)`; for 1 rep, the weight itself |
| Overload | against the previous session of the same exercise. `progressed`: e1RM ≥ +1%, or volume ≥ +2.5% with top weight not lower. `regressed`: e1RM ≤ -2.5%, or volume ≤ -10% with top weight not higher. Otherwise `held`; `first` with no history. If both sides match, `progressed` wins. Bodyweight lifts compare total reps: more, equal or fewer |
| Next target | top RPE ≤ 8: +2.5 kg, same reps. RPE above 8 and below 9.5, or not logged: same weight, +1 rep. RPE ≥ 9.5: repeat. Bodyweight: +1 rep |

**Readiness (0 to 100).** Each component scores 0 to 100, then a weighted mean over the components that have data:

| Component | Weight | 100 when | 0 when |
|---|---|---|---|
| Sleep vs target | 0.35 | ≥ 100% of target | ≤ 60% |
| HRV vs 30-day baseline | 0.30 | ≥ 105% | ≤ 75% |
| RHR vs 30-day baseline | 0.15 | ≤ 98% | ≥ 112% |
| Training load, 7-day vs 28-day weekly mean | 0.10 | ≤ 1.0 | ≥ 1.8 |
| Check-in (energy, inverse soreness) | 0.10 | best answers | worst answers |

Linear in between. Baselines exclude the day itself and need 7+ days. Sleep or HRV must be present, otherwise readiness is
`null` and the UI says so. Bands: `ready` ≥ 70, `moderate` 45 to 69, `recover` < 45.

This is a training heuristic, not a medical measure, and the UI does not claim otherwise.

## Adjustment engine

A pure function of readiness, today's planned session and events starting within 48 hours. The first matching rule wins
and returns one action (`keep`, `reduce`, `swap`, `rest`), a concrete session, optional target changes and the reasons.

1. Race within 48 h: swap for 20 min easy movement; raise carbs and water.
2. `recover` band: heavy or moderate becomes 20 min mobility; easy becomes rest.
3. Flight or trip within 24 h with a heavy session: swap for 20 min mobility; +500 ml water.
4. Exam or busy day within 24 h with a heavy session: cut to the main lift at 60% of usual sets.
5. `moderate` band with a heavy session: keep the lifts, drop a third of the sets, cap at RPE 7.
6. Late dinner today: keep the session; hold back about 30% of calories for the evening.
7. Otherwise: keep the plan.

Windows are inclusive: exactly 24.0 h and 48.0 h match. An event with no end time lasts until the end of its local start day.
Events already under way: race, exam and busy day still match their rule. Flight and trip match only until the end of the day they
start, so a week away does not cancel every heavy session. Rule 1 also applies on a rest day or with no plan: carbs and water
still rise; a planned rest day stays rest (`keep`), and no plan becomes the easy session (`swap`).

## Briefing lifecycle

`GET /api/today` never waits for an LLM. It returns the cached LLM takeaways if their `input_hash` still matches, otherwise the
rule-based ones, with an `llm_status`: `off` (no key), `pending` (none generated today, the UI requests one), `fresh`, `stale`
(inputs changed, the UI offers a refresh) or `failed`. The hash covers briefing inputs only (readiness, trends to yesterday,
events, plan, check-in, and which adjustment rule fired), so logging a glass of water does not invalidate it, but a flight coming
inside the 24-hour window does.

## API

Every response is `{ "success", "data", "error", "meta" }`. `backend/openapi.json` is the contract; frontend types are
generated from it, so drift fails the type check.

## MCP server

`backend/mcp_server.py`, stdio, uses the services directly, so the API does not need to be running.

| Tool | Writes | Notes |
|---|---|---|
| `get_daily_summary` | no | same data as Today |
| `get_upcoming_events` | no | |
| `get_trends` | no | 7 to 90 days, default 30 |
| `log_quick_entry` | yes | not registered when `MCP_ALLOW_WRITES=false` |

## Security

- Non-loopback clients can only reach `/api/ingest/*`, and only with `INGEST_TOKEN`. No token set means no LAN access.
- State-changing requests with a foreign `Origin` are refused, and `Host` is allow-listed (CSRF, DNS rebinding).
- The browser calls the API directly with a CORS allow-list. There is no Next.js proxy: it would make LAN requests look like loopback
  ones, and it truncates large uploads.
- Requests from other websites are refused before rate limiting, so they cannot use up the user's allowance.
- Upload size caps, zip-bomb limits, a size limit per record, no entity expansion or DTD attribute defaults, rate limits on ingest and briefing refresh.
- With an LLM key set, the summary JSON goes to that provider: daily averages, readiness, goals, check-in scores, event titles, and
  exercise and session names with recent lifts. Nothing is sent without a key.

## Rejected

- **SQLite:** simpler, but Postgres was specified.
- **LLM parsing for quick-add:** slow, costs money, fails offline. A small grammar covers the phrases people type, and a
  miss returns examples rather than a guess.
- **LLM tool calling over the database:** breaks principle 1.
