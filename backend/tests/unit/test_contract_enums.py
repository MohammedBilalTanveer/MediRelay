"""Contract-drift guard: code enums must equal docs/DOMAIN_RULES.md §1 and §18 exactly."""

from __future__ import annotations

import re
from enum import StrEnum
from pathlib import Path

import pytest

from app.algorithms import enums

DOMAIN_RULES = Path(__file__).resolve().parents[3] / "docs" / "DOMAIN_RULES.md"


def _section(text: str, start: str, end: str) -> str:
    return text.split(start, 1)[1].split(end, 1)[0]


def _doc_enums() -> dict[str, set[str]]:
    section = _section(DOMAIN_RULES.read_text(encoding="utf-8"), "## 1. Canonical enums", "## 2.")
    result: dict[str, set[str]] = {}
    for line in section.splitlines():
        match = re.match(r"\|\s*`([a-z_]+)`\s*\|(.+)\|\s*$", line)
        if match:
            result[match.group(1)] = set(re.findall(r"`([^`]+)`", match.group(2)))
    return result


def _class_name(doc_name: str) -> str:
    return "".join(part.capitalize() for part in doc_name.split("_"))


DOC_ENUMS = _doc_enums()


def test_doc_enum_table_was_parsed() -> None:
    # role removed, actor_type + created_source added (D-044); expiry_recommended_action (D-087)
    assert len(DOC_ENUMS) == 23


@pytest.mark.parametrize("doc_name", sorted(DOC_ENUMS))
def test_enum_values_match_domain_rules(doc_name: str) -> None:
    enum_cls = getattr(enums, _class_name(doc_name))
    assert issubclass(enum_cls, StrEnum)
    assert {member.value for member in enum_cls} == DOC_ENUMS[doc_name]


def test_reason_codes_match_registry() -> None:
    section = _section(
        DOMAIN_RULES.read_text(encoding="utf-8"), "## 18. Reason code registry", "## 19."
    )
    documented = set(re.findall(r"`([A-Z][A-Z0-9_]+)`", section))
    assert {code.value for code in enums.ReasonCode} == documented
