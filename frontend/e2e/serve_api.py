"""Serve the API for the end-to-end tests on a fresh, seeded database. Playwright starts this.

It never uses DATABASE_URL: the database is E2E_DATABASE_URL, and a name without "test" is refused.
"""

import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "backend"
DEFAULT_URL = "postgresql+psycopg://fitness:fitness@127.0.0.1:5432/fitness_os_e2e_test"
API_PORT = 8010

sys.path.insert(0, str(BACKEND))
os.chdir(BACKEND)
os.environ.update(
    DATABASE_URL=os.environ.get("E2E_DATABASE_URL") or DEFAULT_URL,
    APP_TIMEZONE="Asia/Kolkata",
    FRONTEND_ORIGINS="http://127.0.0.1:3010",
    ALLOWED_HOSTS="",
    INGEST_TOKEN="",
    LLM_PROVIDER="",
)


def main() -> None:
    import uvicorn
    from sqlalchemy import make_url

    from app.db import get_sessionmaker
    from app.services import demo
    from app.time import get_now
    from tests.support.database import create_empty, migrate, require_test_database

    url = make_url(os.environ["DATABASE_URL"])
    require_test_database(url)
    create_empty(url)
    migrate(url)
    with get_sessionmaker().begin() as db:
        demo.seed(db, get_now())
    uvicorn.run("app.main:app", host="127.0.0.1", port=API_PORT, log_level="warning")


if __name__ == "__main__":
    main()
