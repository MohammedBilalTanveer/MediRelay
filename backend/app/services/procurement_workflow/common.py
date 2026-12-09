"""Shared narrow helpers for procurement workflow mutations."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.enums import ProcurementStatus
from app.algorithms.forecasting import select_supplier_option
from app.algorithms.types import SupplierOption
from app.core.errors import ConflictError, NotFoundError
from app.models import ProcurementProposal
from app.services.proposal_codes import next_proposal_code

ENTITY = "procurement_proposal"


def next_code(session: Session, year: int) -> str:
    return next_proposal_code(
        session,
        prefix=f"PRO-{year}-",
        advisory_lock_id=7_000_002,
        code_column=ProcurementProposal.proposal_code,
    )


def lock(session: Session, proposal_id: uuid.UUID) -> ProcurementProposal:
    row = session.scalars(
        select(ProcurementProposal)
        .where(ProcurementProposal.id == proposal_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one_or_none()
    if row is None:
        raise NotFoundError("Procurement proposal not found.")
    return row


def require(
    proposal: ProcurementProposal,
    allowed: tuple[ProcurementStatus, ...],
    action: str,
) -> None:
    if proposal.status not in {status.value for status in allowed}:
        raise ConflictError(
            f"Cannot {action} a procurement proposal in status '{proposal.status}' (PW1).",
            details={
                "current_status": proposal.status,
                "allowed_from": [status.value for status in allowed],
                "action": action,
            },
        )


def state(proposal: ProcurementProposal) -> dict[str, Any]:
    return {
        "status": proposal.status,
        "proposal_code": proposal.proposal_code,
    }


def supplier_option(
    options: tuple[SupplierOption, ...],
    supplier_id: uuid.UUID,
    as_of: date,
) -> SupplierOption | None:
    return select_supplier_option(
        [option for option in options if option.supplier_id == str(supplier_id)],
        as_of,
    )
