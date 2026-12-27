# HANDOVER

The working reference for this repo. Read this first, then `docs/plans/2026-12-27-fitness-os-design.md` for the reasoning.
Update it in the same commit as the work it describes.

## Status

| Area | State | Notes |
|---|---|---|
| Design doc, schema, API contract | Done | 13 tables, 33 operations, `backend/openapi.json` |
| Backend: analytics, all services, quick-add, Apple Health ingest, demo data | Done | tested against Postgres 16 |
| AI coach (Anthropic, OpenAI, Gemini) | Done, never called live | tested with fakes only, no API keys were available |
| MCP server | Done | 4 tools, tested over stdio |
| Frontend: four views, quick-add, themes | Done | checked in Chromium only |
| Tests | Done | 1,399 backend (98% branch coverage), 53 frontend unit, 13 browser |
| CI | Running on GitHub | backend, frontend, browser tests, and the README's Docker path |

## Next steps

1. Import a real iPhone export, then check weight, sleep and step totals against the Health app.
2. Add an API key, press "Refresh takeaways", and judge the wording of the coaching.
3. Show weeks before the first workout as "no data" in the weekly volume chart.
4. Check Firefox and Safari.

## How the work is split

| Role | Owns | Does not touch |
|---|---|---|
| Orchestrator / planner | contract (`models`, `schemas`, `api`, `enums`), docs, integration, commits | |
| Coding agent | `backend/app/{services,analytics,ingest,parsing,coach}`, `backend/scripts`, `backend/mcp_server.py` | `backend/tests`, `frontend` |
| Design agent | `frontend`, `docs/DESIGN_SYSTEM.md` | `backend` |
| Testing agent | `backend/tests`, `frontend/e2e` | implementation code; reports bugs instead |

Tests are written from the design doc, not from the implementation, so they can catch misreadings of the spec.

## Rules that are easy to break

- **The repo is public.** Never commit `.env`, `export.xml`, or anything with real health data.
- **Missing is not zero.** A day with no record is `null`. Never fill gaps with 0.
- **No maths in the LLM prompt or the frontend.** Numbers come from `app/analytics`.
- **Only `app/time.py` reads the clock.** Everything else takes `now` or a date.
- **Changing a schema?** Run `python -m scripts.export_openapi`, then regenerate the frontend types.

## Environment notes

- Docker Desktop's WSL integration is off on the development machine, so `docker compose` does not work inside WSL there.
  `python -m scripts.local_postgres start` runs the same Postgres 16 without Docker or root. CI covers the Docker path.
- Tools are slow on `/mnt/d`. A virtualenv on the Linux disk is much faster:
  `export UV_PROJECT_ENVIRONMENT=~/.cache/fitness-os/venv`.

## Behaviour worth knowing

- **Quick-add:** presses, rows, curls and deadlifts without a weight are refused unless you type "bodyweight".
- **Weight and sleep:** a weigh-in with a real time beats the phone's day total. Sleep you type overrides measured sleep.
- **Demo data:** adding a set to a demo workout, or editing a demo event, makes it yours, so clearing demo data keeps it.
- **AI coach:** default models are in `backend/app/coach/provider_*.py`, taken from each vendor's docs on 2026-12-27. A refresh with
  unchanged inputs returns the cached text and costs nothing. Takeaways with a number the app did not compute are dropped.

## Known limits

- No LLM has been called for real, so the quality of the coaching text is unknown.
- No real phone export has been imported. Health Auto Export's docs do not confirm the field name for weight, so both
  `weight_body_mass` and `body_mass` are accepted.
- A 200,000-record export takes about 40 s. Exports with millions of records take several minutes in one request.

- Gym loads 300.5 kB of gzipped JavaScript against a 300 kB budget, mostly Recharts, React and Next.
- Weeks before your first workout show as zero in the weekly volume chart. They should be "no data" (`services/gym.py`, `summary`).
- The readiness marks at 45 and 70 are hard-coded in the frontend. The API does not return the limits.
- A check-in can be changed but not deleted.

- The coach check confirms that a number exists in the summary, not that it is attached to the right metric.
- Not covered by automated tests: real LLM calls, Firefox and Safari, the light theme, accessibility (axe was run by hand once).

## Log

- **2026-12-27** Design doc, schema with first migration (upgrade, downgrade and drift checked on Postgres 16), API contract,
  local-only security middleware.
- **2026-12-27** Analytics engine, services and demo seed. Fixed on the way: commits happened after the response was sent; crashes
  reached the browser without a CORS header; extreme dates, oversized ids and NUL characters caused 500s, and one bad event date
  broke every later read of the event list. All input times are now stored and returned in UTC.
- **2026-12-27** Quick-add grammar, JSON and XML ingest, body-size caps, LLM providers with a number-grounding check, MCP server.
  Fixed on the way: a plan change during the day left cached AI advice marked fresh; a weight typed by hand lost to the phone's
  day total.
- **2026-12-27** Security review of the backend. Fixed: a website open in the same browser could use up the rate limit and lock the
  user out; a tiny hostile export could exhaust memory (attribute defaults in the DTD, or one endless record). Attacks replayed
  after the fix: refused, with at most 34 MB of extra memory. No known vulnerabilities in the locked Python packages (OSV).
- **2026-12-27** Frontend: design system, four views, quick-add with undo, dark and light themes, nonce-based CSP. Numbers inside
  sentences are set in the monospace face too, as the brief asks.
- **2026-12-27** Final test pass: suite stable serially and in random order, 20 of 20 deliberate breaks caught, browser tests for the
  main flows. A fresh clone was set up by following the README and all four pages loaded.
