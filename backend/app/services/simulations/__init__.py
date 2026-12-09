"""Scenario simulation public facade.

Snapshot loading, event conversion, persistence, comparison and live proposal creation are
separated in focused modules while existing service imports remain stable.
"""

from __future__ import annotations

from app.services.simulations.comparison import (
    comparison,
    comparison_from_results,
)
from app.services.simulations.proposals import create_proposal
from app.services.simulations.queries import (
    get_run,
    list_runs,
    run_detail,
    run_summary,
)
from app.services.simulations.runs import (
    ComputedRun,
    compute_run,
    run_scenario,
)
from app.services.simulations.snapshot import build_snapshot

__all__ = [
    "ComputedRun",
    "build_snapshot",
    "comparison",
    "comparison_from_results",
    "compute_run",
    "create_proposal",
    "get_run",
    "list_runs",
    "run_detail",
    "run_scenario",
    "run_summary",
]
