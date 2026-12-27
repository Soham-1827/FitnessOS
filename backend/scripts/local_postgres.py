"""Run PostgreSQL 16 without Docker or root, using the binaries from the dev dependencies.

    uv run python -m scripts.local_postgres start | stop | status

Uses the same port, user and database as docker-compose.yml, so DATABASE_URL does not change.
Data lives in ~/.local/share/fitness-os/pgdata, because Postgres refuses the open permissions
of a Windows drive mounted in WSL.
"""

import argparse
import os
import subprocess
import tempfile
from pathlib import Path

from sqlalchemy.engine import URL, make_url

from app.config import get_config

STATE = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "fitness-os"


def binaries() -> Path:
    import pixeltable_pgserver

    return Path(pixeltable_pgserver.__file__).parent / "pginstall" / "bin"


def run(tool: str, *args: str, check: bool = True, env: dict[str, str] | None = None) -> int:
    command = [str(binaries() / tool), *args]
    return subprocess.run(command, check=check, env={**os.environ, **(env or {})}).returncode


def init_cluster(data: Path, url: URL) -> None:
    data.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".pw") as password_file:
        password_file.write(url.password or "")
        password_file.flush()
        run(
            "initdb",
            f"--pgdata={data}",
            f"--username={url.username}",
            f"--pwfile={password_file.name}",
            "--auth=scram-sha-256",
            "--encoding=UTF8",
            "--locale=C.UTF-8",
        )


def is_running(data: Path) -> bool:
    if not (data / "PG_VERSION").exists():
        return False
    command = [str(binaries() / "pg_ctl"), "status", "-D", str(data)]
    return subprocess.run(command, capture_output=True).returncode == 0


def start(data: Path, url: URL) -> None:
    if is_running(data):
        print("Already running.")
        return
    if not (data / "PG_VERSION").exists():
        init_cluster(data, url)
    options = f"-p {url.port or 5432} -c listen_addresses=127.0.0.1 -c unix_socket_directories=''"
    log = data.parent / "postgres.log"
    run("pg_ctl", "start", "-w", "-D", str(data), "-l", str(log), "-o", options)
    ensure_database(url)
    print(f"Postgres is ready on 127.0.0.1:{url.port or 5432}. Log: {log}")


def ensure_database(url: URL) -> None:
    import psycopg
    from psycopg import sql

    with psycopg.connect(
        host="127.0.0.1",
        port=url.port or 5432,
        user=url.username,
        password=url.password,
        dbname="postgres",
        autocommit=True,
    ) as conn:
        found = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", [url.database])
        if found.fetchone() is None:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(url.database or "")))


def main() -> int:
    parser = argparse.ArgumentParser(description="PostgreSQL without Docker")
    parser.add_argument("command", choices=["start", "stop", "status"])
    command = parser.parse_args().command
    data = STATE / "pgdata"
    if command == "start":
        start(data, make_url(get_config().database_url))
    elif command == "stop":
        if is_running(data):
            run("pg_ctl", "stop", "-D", str(data), "-m", "fast")
        else:
            print("Not running.")
    else:
        print("running" if is_running(data) else "stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
