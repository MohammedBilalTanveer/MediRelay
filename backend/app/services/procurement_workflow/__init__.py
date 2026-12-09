"""Procurement workflow public facade.

Mutations and reads are separated by command and query modules; this facade preserves existing
service imports for API routes and tests.
"""

from __future__ import annotations

from app.services.procurement_workflow.create import create_proposal
from app.services.procurement_workflow.decisions import approve, cancel, reject
from app.services.procurement_workflow.fulfilment import (
    order_simulated,
    receive_simulated,
)
from app.services.procurement_workflow.queries import (
    proposal_detail,
    proposal_rows,
)

__all__ = [
    "approve",
    "cancel",
    "create_proposal",
    "order_simulated",
    "proposal_detail",
    "proposal_rows",
    "receive_simulated",
    "reject",
]
