"""Fill the app with 30 days of demo data, or remove it again.

python -m scripts.seed_demo_data              # replace the demo data with a fresh 30 days
python -m scripts.seed_demo_data --days 60
python -m scripts.seed_demo_data --clear      # remove demo data, keep your own entries
"""

import argparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_sessionmaker
from app.enums import Source
from app.services import demo
from app.time import get_now

MIN_DAYS, MAX_DAYS = 7, 365


def has_own_data(db: Session) -> bool:
    return any(
        db.scalar(select(model).where(model.source != Source.DEMO).limit(1)) is not None
        for model in demo.DEMO_MODELS
    )


def day_count(raw: str) -> int:
    days = int(raw)
    if not MIN_DAYS <= days <= MAX_DAYS:
        raise argparse.ArgumentTypeError(f"must be between {MIN_DAYS} and {MAX_DAYS}")
    return days


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Add or remove Fitness OS demo data.")
    parser.add_argument("--days", type=day_count, default=30)
    parser.add_argument("--clear", action="store_true", help="only remove existing demo data")
    parser.add_argument("--force", action="store_true", help="add demo data next to your own")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    with get_sessionmaker().begin() as db:
        if args.clear:
            print(f"Removed {demo.clear(db)} demo rows.")
            return 0
        if has_own_data(db) and not args.force:
            print(
                "This database already holds your own entries. Demo data would mix with them.\n"
                "Add --force if that is what you want. --clear removes demo rows again later."
            )
            return 1
        counts = demo.seed(db, get_now(), args.days)
    print("Added " + ", ".join(f"{count} {table}" for table, count in counts.items()) + ".")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
