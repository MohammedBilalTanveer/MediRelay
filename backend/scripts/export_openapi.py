"""Export the FastAPI OpenAPI document for frontend validation and type generation.

Two files are written: the full document (types, contract tests) and a response contract that
keeps only the JSON response schemas the browser validates against, without descriptive keywords
(D-081). The application bundle ships only the smaller file.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from app.main import app

ROOT = Path(__file__).resolve().parents[2]
GENERATED = ROOT / "frontend" / "src" / "generated"
OPENAPI_PATH = GENERATED / "openapi.json"
RESPONSE_CONTRACT_PATH = GENERATED / "response-contract.json"

# Keywords the frontend validator treats as annotations (frontend/src/lib/api/json-schema.ts).
ANNOTATION_KEYWORDS = frozenset(
    {
        "title",
        "description",
        "default",
        "format",
        "discriminator",
        "examples",
        "deprecated",
        "readOnly",
        "writeOnly",
    }
)
_SCHEMA_MAPS = frozenset({"properties"})
_SCHEMA_VALUES = frozenset({"items", "additionalProperties"})
_SCHEMA_LISTS = frozenset({"anyOf", "oneOf", "allOf"})


def strip_annotations(schema: Any) -> Any:
    """Drop annotation keywords; property names and enum/const values are left untouched."""
    if not isinstance(schema, dict):
        return schema
    stripped: dict[str, Any] = {}
    for key, value in schema.items():
        if key in ANNOTATION_KEYWORDS:
            continue
        if key in _SCHEMA_MAPS:
            stripped[key] = {name: strip_annotations(sub) for name, sub in value.items()}
        elif key in _SCHEMA_VALUES:
            stripped[key] = strip_annotations(value)
        elif key in _SCHEMA_LISTS:
            stripped[key] = [strip_annotations(sub) for sub in value]
        else:
            stripped[key] = value
    return stripped


def response_contract(document: dict[str, Any]) -> dict[str, Any]:
    """`paths[template][method][status]` → JSON response schema, plus the shared schemas."""
    paths: dict[str, dict[str, dict[str, Any]]] = {}
    for template, item in document["paths"].items():
        for method, operation in item.items():
            for status, response in operation.get("responses", {}).items():
                schema = response.get("content", {}).get("application/json", {}).get("schema")
                if schema is not None:
                    by_method = paths.setdefault(template, {}).setdefault(method, {})
                    by_method[status] = strip_annotations(schema)
    schemas = {
        name: strip_annotations(schema)
        for name, schema in document["components"]["schemas"].items()
    }
    return {"paths": paths, "schemas": schemas}


def _serialize(value: dict[str, Any]) -> str:
    return json.dumps(value, indent=2, sort_keys=True) + "\n"


def generated_files() -> dict[Path, str]:
    document = app.openapi()
    return {
        OPENAPI_PATH: _serialize(document),
        RESPONSE_CONTRACT_PATH: _serialize(response_contract(document)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="fail if the checked-in frontend OpenAPI files are stale",
    )
    args = parser.parse_args()
    files = generated_files()

    if args.check:
        for path, content in files.items():
            if not path.is_file():
                parser.error(f"{path} is missing; run `python -m scripts.export_openapi`")
            if path.read_text(encoding="utf-8") != content:
                parser.error(f"{path.name} is stale; run `python -m scripts.export_openapi`")
        return 0

    GENERATED.mkdir(parents=True, exist_ok=True)
    for path, content in files.items():
        path.write_text(content, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
