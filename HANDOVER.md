# HANDOVER

The working reference for this repo. Read this first, then `docs/plans/2026-12-27-fitness-os-design.md` for the reasoning.
Update it in the same commit as the work it describes.

## Status

| Area | State | Notes |
|---|---|---|
| Design doc, schema, API contract | Done | 13 tables, 33 operations, `backend/openapi.json` |
| Backend services and analytics | In progress | signatures are final, bodies are `NotImplementedError` |
| Frontend | In progress | |
| Tests | In progress | |
| MCP server | Not started | |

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
  `python -m scripts.local_postgres start` runs the same Postgres 16 without Docker or root. `docker-compose.yml` has not
  been run yet.
- Tools are slow on `/mnt/d`. A virtualenv on the Linux disk is much faster:
  `export UV_PROJECT_ENVIRONMENT=~/.cache/fitness-os/venv`.

## Log

- **2026-12-27** Design doc, schema with first migration (upgrade, downgrade and drift checked on Postgres 16), API contract,
  local-only security middleware.
