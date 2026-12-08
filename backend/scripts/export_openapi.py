"""Export the FastAPI OpenAPI document for frontend validation and type generation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.main import app

ROOT = Path(__file__).resolve().parents[2]
OPENAPI_PATH = ROOT / "frontend" / "src" / "generated" / "openapi.json"


def serialized_openapi() -> str:
    return json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="fail if the checked-in frontend OpenAPI document is stale",
    )
    args = parser.parse_args()
    generated = serialized_openapi()

    if args.check:
        if not OPENAPI_PATH.is_file():
            parser.error(f"{OPENAPI_PATH} is missing; export the OpenAPI document first")
        if OPENAPI_PATH.read_text(encoding="utf-8") != generated:
            parser.error("OpenAPI document is stale; run `python -m scripts.export_openapi`")
        return 0

    OPENAPI_PATH.parent.mkdir(parents=True, exist_ok=True)
    OPENAPI_PATH.write_text(generated, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
