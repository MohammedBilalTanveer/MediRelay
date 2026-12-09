"""Load the deterministic synthetic demo dataset (docs/SEED_DATA_SPEC.md).

Usage (from backend/):  .venv/Scripts/python -m scripts.seed_demo_data [--if-empty]

Refuses to run unless APP_DATA_MODE=synthetic and APP_MODE=demo. `--if-empty` seeds only a
database that has no facilities yet, so a restart never overwrites data. Otherwise replaces all
synthetic demo tables in one transaction.
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import text

from app.core.clock import build_clock
from app.core.config import get_settings
from app.db.session import Database
from app.seed.loader import load_seed


def _parse(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Load the synthetic demo dataset.")
    parser.add_argument(
        "--if-empty",
        action="store_true",
        help="Seed only when the facilities table is empty (safe on every start).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse([] if argv is None else argv)
    settings = get_settings()
    if settings.app_data_mode != "synthetic" or settings.app_mode != "demo":
        print(
            "Refusing to seed: require APP_DATA_MODE=synthetic and APP_MODE=demo.",
            file=sys.stderr,
        )
        return 2

    business_date = build_clock(settings).today()
    database = Database(
        settings.database_url, connect_timeout_seconds=settings.database_connect_timeout_seconds
    )
    try:
        with database.session() as session:
            if args.if_empty:
                existing = session.execute(text("SELECT count(*) FROM facilities")).scalar_one()
                if existing:
                    print(f"Demo data already present ({existing} facilities); nothing to do.")
                    return 0
            summary = load_seed(session, business_date)
    finally:
        database.dispose()

    print(f"Seeded synthetic demo data for business date {summary.business_date.isoformat()}:")
    for table, count in summary.counts.items():
        print(f"  {table:<22} {count:>6}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
