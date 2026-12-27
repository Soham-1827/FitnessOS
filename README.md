# Fitness OS

A local-first fitness dashboard for one person. It reads your Apple Watch data, makes logging take seconds, and gives one
concrete recommendation each morning based on how recovered you are and what is on your calendar in the next 48 hours.

Python computes every number. An AI model is optional and only writes the wording.

| View | What it answers |
|---|---|
| Today | What should I do today? Readiness, the adjusted session, water, food, check-in |
| Gym | Am I getting stronger? Sessions, volume, progress per exercise |
| Trends | Which way is it going? Sleep, HRV, resting heart rate, steps, weight |
| Events & Goals | What is coming up, and what am I aiming for? Also imports and settings |

## Run it

You need [uv](https://docs.astral.sh/uv/), Node 20.19 or newer, and either Docker or the no-Docker option below.

**1. Configure and start the database**

```bash
cp .env.example .env        # set APP_TIMEZONE, for example Asia/Kolkata
docker compose up -d --wait
```

No Docker? This runs the same PostgreSQL 16 on Linux, macOS or WSL, without root:

```bash
cd backend && uv run python -m scripts.local_postgres start && cd ..
```

**2. Start the API** (first terminal)

```bash
cd backend
uv sync
uv run alembic upgrade head
uv run python -m scripts.seed_demo_data     # optional: 30 days of demo data
uv run uvicorn app.main:app --port 8000
```

**3. Start the app** (second terminal)

```bash
cd frontend
npm ci
npm run dev
```

Open <http://localhost:3000>. Press Ctrl+K or Cmd+K anywhere to log something.

When you are ready for your own data, remove the demo data from the notice on Today, or run
`uv run python -m scripts.seed_demo_data --clear`. Your own entries are kept.

> **On WSL?** If the repo is on a Windows drive (`/mnt/c`, `/mnt/d`), installs and builds are slow. Cloning it inside the
> Linux file system is much faster.

## Quick add

| Type | Saves |
|---|---|
| `drank 500ml water`, `2 glasses of water` | water |
| `ate chicken rice bowl 650 cal 45g protein` | a meal (calories are required) |
| `bench press 3x10 80kg`, `squat 5x5 @ 100kg rpe 8`, `pull ups 3x8` | sets, added to today's workout |
| `weight 78.4kg`, `slept 7h 30m`, `ran 5km 27min` | weight, sleep, a run |

## Apple Health

**Full history.** On the iPhone: Health, your picture, Export All Health Data. Upload the zip under Events & Goals. Importing it
again later adds only what is new.

**Automatic sync.** Send JSON to `POST /api/ingest/health-export` from
[Health Auto Export](https://www.healthexportapp.com/) or an iOS Shortcut. The simplest body is one day of totals; leave out
what you do not have:

```json
{"date": "2026-12-27", "steps": 8421, "active_calories": 540, "resting_heart_rate": 55, "hrv": 61, "sleep_hours": 7.4}
```

By default the API only answers to this computer. To let your phone reach it:

1. Set `INGEST_TOKEN` in `.env` to a long random value, and `ALLOWED_HOSTS` to this computer's network address.
2. Start the API with `--host 0.0.0.0`. Other devices can then only post health data, and only with the token.
3. In the phone app, use `http://<that address>:8000/api/ingest/health-export` with the header
   `Authorization: Bearer <your token>`.

This is plain HTTP, so use it only on a network you trust. On WSL, forward the Windows port to WSL's own IP address, never to
`127.0.0.1`: a forward to `127.0.0.1` makes every device on your network look like this computer and skips the token.

## AI coach (optional)

Without a key, the app writes takeaways from built-in rules and sends nothing anywhere. To use a model, set these in `.env` and
restart the API:

```bash
LLM_PROVIDER=anthropic      # or openai, gemini
ANTHROPIC_API_KEY=...       # the key for that provider
LLM_MODEL=                  # optional, overrides the default model
```

A summary is then sent to that provider: daily averages, readiness, goals, your check-in scores, event titles, and the names of
your sessions and exercises with recent lifts. Raw records are
not. Any takeaway containing a number the app did not compute is dropped.

## Claude Desktop and other MCP clients

```json
{
  "mcpServers": {
    "fitness-os": {
      "command": "uv",
      "args": ["run", "--directory", "/absolute/path/to/FitnessOS/backend", "python", "mcp_server.py"]
    }
  }
}
```

If the repo is in WSL and Claude Desktop runs on Windows, use `"command": "wsl"` with
`"args": ["bash", "-lc", "cd /path/in/wsl/FitnessOS/backend && uv run python mcp_server.py"]`.

Tools: `get_daily_summary`, `get_upcoming_events`, `get_trends`, `log_quick_entry`. Only the last one writes; set
`MCP_ALLOW_WRITES=false` to remove it. What a client reads is sent to the model it uses.

## Development

```bash
cd backend
uv run pytest -n 8          # needs the database from step 1; uses its own fitness_os_test databases
uv run ruff check . && uv run ruff format --check . && uv run mypy app scripts mcp_server.py
```

```bash
cd frontend
npm run typecheck && npm run lint && npm test && npm run build
npx playwright install --with-deps chromium   # once
npm run e2e                                   # browser tests, with their own database and ports
```

After changing an API schema, run `uv run python -m scripts.export_openapi` in `backend`, then `npm run types` in `frontend`.

- `HANDOVER.md`: current state, known limits, how the work is organised
- `docs/plans/2026-12-27-fitness-os-design.md`: how it works and why
- `docs/DESIGN_SYSTEM.md`: visual rules

## Privacy

Everything stays in the Postgres database on your computer unless you set an AI key or connect an MCP client. If your fork is
public, never commit `.env` or a health export; `.gitignore` covers the usual names.

Readiness is a training heuristic, not medical advice.
