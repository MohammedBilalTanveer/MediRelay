"""Module size gate (D-084): the backend counterpart of the frontend ESLint `max-lines` rule.

Every Python module under `app/` and `scripts/` stays within 400 lines, counting lines that are
neither blank nor comment-only, so large modules are split by responsibility instead of growing.
"""

from __future__ import annotations

from pathlib import Path

import pytest

MAX_LINES = 400
BACKEND = Path(__file__).resolve().parents[2]
MODULES = sorted(
    path
    for folder in ("app", "scripts")
    for path in (BACKEND / folder).rglob("*.py")
    if "__pycache__" not in path.parts
)


def counted_lines(path: Path) -> int:
    lines = path.read_text(encoding="utf-8").splitlines()
    return sum(1 for line in lines if line.strip() and not line.strip().startswith("#"))


def test_modules_are_found() -> None:
    assert len(MODULES) > 100


@pytest.mark.parametrize("path", MODULES, ids=lambda path: path.relative_to(BACKEND).as_posix())
def test_module_stays_within_the_line_cap(path: Path) -> None:
    assert counted_lines(path) <= MAX_LINES


def test_counting_skips_blank_and_comment_lines(tmp_path: Path) -> None:
    module = tmp_path / "sample.py"
    module.write_text("# comment\n\nvalue = 1\n    # indented comment\nother = 2\n", "utf-8")
    assert counted_lines(module) == 2
