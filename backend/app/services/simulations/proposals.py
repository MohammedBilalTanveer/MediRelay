"""Scenario-to-live-transfer proposal creation."""

from __future__ import annotations

import uuid
from collections.abc import Collection

from sqlalchemy.orm import Session

from app.algorithms.enums import CandidateStatus
from app.algorithms.types import Policy
from app.core.actors import ActorContext
from app.core.clock import Clock
from app.core.errors import BusinessValidationError
from app.schemas import simulations as sch
from app.schemas.workflow import TransferCreate, TransferDetail, TransferItemIn
from app.services import transfers as transfer_service
from app.services.redistribution import redistribution_options
from app.services.refs import load_refs
from app.services.simulations.queries import get_run


def create_proposal(
    session: Session,
    clock: Clock,
    policy: Policy,
    scenario_id: uuid.UUID,
    body: sch.ScenarioProposalCreate,
    actor: ActorContext,
    facility_ids: Collection[uuid.UUID] | None = None,
) -> TransferDetail:
    get_run(session, scenario_id, actor, facility_ids)
    as_of = clock.today()
    options = redistribution_options(
        session,
        as_of,
        policy,
        body.recipient_facility_id,
        body.medicine_id,
        None,
        facility_ids=facility_ids,
    )
    candidate = next(
        (
            candidate
            for candidate in options.candidates
            if candidate.donor.id == body.donor_facility_id
            and candidate.status is CandidateStatus.FEASIBLE
            and candidate.transfer_quantity > 0
        ),
        None,
    )
    if candidate is None:
        raise BusinessValidationError(
            "Live data no longer supports a transfer from this donor.",
            details={
                "reason_codes": ["NO_FEASIBLE_DONOR_ON_LIVE_DATA"],
                "failed_checks": [],
            },
        )
    proposal = TransferCreate(
        donor_facility_id=body.donor_facility_id,
        recipient_facility_id=body.recipient_facility_id,
        medicine_id=body.medicine_id,
        items=[
            TransferItemIn(
                inventory_batch_id=batch.batch_id,
                quantity=batch.quantity,
            )
            for batch in candidate.batches
            if batch.quantity > 0
        ],
        notes=f"From scenario run {scenario_id}; revalidated on live data.",
    )
    proposal_id = transfer_service.create_transfer(
        session,
        clock,
        policy,
        proposal,
        actor,
    )
    facilities, medicines = load_refs(session)
    return transfer_service.transfer_detail(
        session,
        clock,
        policy,
        proposal_id,
        facilities,
        medicines,
    )
