"""Transfer proposal creation and proposal-code allocation."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.enums import CreatedSource, TransferStatus
from app.algorithms.types import Policy
from app.core.actors import ActorContext
from app.core.clock import Clock
from app.core.errors import BusinessValidationError
from app.models import InventoryBatch, TransferItem, TransferProposal
from app.schemas.workflow import TransferCreate
from app.services.audit import write_audit
from app.services.locking import write_transaction
from app.services.proposal_codes import next_proposal_code
from app.services.transfers.constants import TRANSFER_ENTITY_TYPE
from app.services.transfers.validation import validate_transfer

ALGORITHM_VERSION = "redistribution-1.0.0"


def _next_code(session: Session, year: int) -> str:
    return next_proposal_code(
        session,
        prefix=f"TRF-{year}-",
        advisory_lock_id=7_000_001,
        code_column=TransferProposal.proposal_code,
    )


def create_transfer(
    session: Session, clock: Clock, policy: Policy, body: TransferCreate, actor: ActorContext
) -> uuid.UUID:
    as_of = clock.today()
    with write_transaction(session, policy):
        horizon = body.horizon_days or policy.redistribution_horizon_days
        validation = validate_transfer(
            session,
            as_of,
            policy,
            donor_id=body.donor_facility_id,
            recipient_id=body.recipient_facility_id,
            medicine_id=body.medicine_id,
            horizon_days=horizon,
            items=[(item.inventory_batch_id, item.quantity) for item in body.items],
        )
        if (
            not validation.passed
            or validation.candidate is None
            or validation.route_id is None
            or validation.arrival_date is None
        ):
            raise BusinessValidationError(
                "The transfer proposal does not pass validation on live data.",
                details=validation.error_details(),
            )
        batches = {
            batch.id: batch
            for batch in session.scalars(
                select(InventoryBatch).where(
                    InventoryBatch.id.in_([item.inventory_batch_id for item in body.items])
                )
            )
        }
        proposal_id = uuid.uuid4()
        proposal = TransferProposal(
            id=proposal_id,
            proposal_code=_next_code(session, as_of.year),
            donor_facility_id=body.donor_facility_id,
            recipient_facility_id=body.recipient_facility_id,
            medicine_id=body.medicine_id,
            route_id=validation.route_id,
            status=TransferStatus.PROPOSED.value,
            proposed_quantity=sum(item.quantity for item in body.items),
            estimated_transport_days=validation.transport_days or 0,
            proposed_arrival_date=validation.arrival_date,
            decision_summary=validation.summary,
            evidence={**validation.candidate, "horizon_days": horizon},
            notes=body.notes or None,
            algorithm_version=ALGORITHM_VERSION,
            created_source=CreatedSource.DEMO_UI.value,
            created_by_user_id=actor.user_id,
        )
        session.add(proposal)
        session.flush()
        for item in sorted(body.items, key=lambda value: str(value.inventory_batch_id)):
            session.add(
                TransferItem(
                    id=uuid.uuid4(),
                    transfer_proposal_id=proposal_id,
                    inventory_batch_id=item.inventory_batch_id,
                    quantity=item.quantity,
                    expiry_date_at_proposal=batches[item.inventory_batch_id].expires_on,
                )
            )
        write_audit(
            session,
            clock,
            action="TRANSFER_PROPOSED",
            entity_type=TRANSFER_ENTITY_TYPE,
            entity_id=proposal_id,
            before=None,
            after={
                "status": "proposed",
                "proposal_code": proposal.proposal_code,
                "quantity": proposal.proposed_quantity,
                "items": [
                    {"inventory_batch_id": str(item.inventory_batch_id), "quantity": item.quantity}
                    for item in body.items
                ],
            },
            reason=body.notes or None,
            actor=actor,
            scope_facility_ids={
                body.donor_facility_id,
                body.recipient_facility_id,
            },
        )
    return proposal_id
