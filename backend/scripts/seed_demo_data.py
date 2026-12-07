"""Load the deterministic synthetic demo dataset (docs/SEED_DATA_SPEC.md).

Usage (from backend/):  .venv/Scripts/python -m scripts.seed_demo_data

Refuses to run unless APP_MODE=demo and APP_ENV is not production (no-login demo boundary,
D-044). Replaces ALL demo tables in one transaction.
"""

from __future__ import annotations

import sys

from app.core.clock import build_clock
from app.core.config import get_settings
from app.db.session import Database
from app.seed.loader import load_seed


def main() -> int:
    settings = get_settings()
    if not settings.demo_actions_enabled:
        print("Refusing to seed: APP_MODE is not demo.", file=sys.stderr)
        return 2
    if settings.is_production:
        print("Refusing to seed: APP_ENV is production.", file=sys.stderr)
        return 2

    business_date = build_clock(settings).today()
    database = Database(
        settings.database_url, connect_timeout_seconds=settings.database_connect_timeout_seconds
    )
    try:
        with database.session() as session:
            summary = load_seed(session, business_date)
    finally:
        database.dispose()

    print(f"Seeded synthetic demo data for business date {summary.business_date.isoformat()}:")
    for table, count in summary.counts.items():
        print(f"  {table:<22} {count:>6}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
