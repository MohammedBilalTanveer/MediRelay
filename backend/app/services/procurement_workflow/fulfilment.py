"""Simulated procurement ordering and receipt side effects."""

from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.enums import (
    BatchStatus,
    MovementType,
    ProcurementStatus,
    ReasonCode,
    ShipmentStatus,
)
from app.algorithms.types import Policy, SupplierOption
from app.core.actors import ActorContext
from app.core.clock import Clock
from app.core.errors import BusinessValidationError, ConflictError
from app.models import (
    IncomingShipment,
    InventoryBatch,
    InventoryMovement,
)
from app.repositories.analytics_inputs import load_pair_inputs
from app.schemas.workflow import ProcurementReceive
from app.services.audit import write_audit
from app.services.locking import write_transaction
from app.services.procurement_workflow.common import ENTITY, lock, require, state, supplier_option


def order_simulated(
    session: Session,
    clock: Clock,
    policy: Policy,
    proposal_id: uuid.UUID,
    actor: ActorContext,
) -> None:
    as_of = clock.today()
    with write_transaction(session, policy):
        proposal = lock(session, proposal_id)
        require(proposal, (ProcurementStatus.APPROVED,), "order")
        option: SupplierOption | None = None
        if proposal.supplier_id is not None:
            inputs = load_pair_inputs(
                session,
                as_of,
                facility_ids=[proposal.facility_id],
                medicine_ids=[proposal.medicine_id],
            )
            pair = inputs.get((proposal.facility_id, proposal.medicine_id))
            option = supplier_option(
                pair.supplier_options if pair else (),
                proposal.supplier_id,
                as_of,
            )
        if proposal.supplier_id is None or option is None:
            raise ConflictError(
                "A supplier with a known lead time is required to place a simulated order (PW4).",
                code="REVALIDATION_FAILED",
                details={
                    "reason_codes": [ReasonCode.LEAD_TIME_UNKNOWN.value],
                    "failed_checks": [
                        {
                            "check": "supplier_lead_time",
                            "reason_code": ReasonCode.LEAD_TIME_UNKNOWN.value,
                            "detail": "No active supplier lead time on the business date.",
                        }
                    ],
                },
            )
        before = state(proposal)
        arrival = as_of + timedelta(days=option.lead_time_days)
        shipment = IncomingShipment(
            id=uuid.uuid4(),
            supplier_id=proposal.supplier_id,
            facility_id=proposal.facility_id,
            medicine_id=proposal.medicine_id,
            quantity=proposal.requested_quantity,
            expected_arrival_date=arrival,
            status=ShipmentStatus.CONFIRMED.value,
            reference_code=proposal.proposal_code,
            procurement_proposal_id=proposal.id,
        )
        session.add(shipment)
        proposal.status = ProcurementStatus.ORDERED_SIMULATED.value
        proposal.estimated_lead_time_days = option.lead_time_days
        proposal.ordered_by_user_id = actor.user_id
        write_audit(
            session,
            clock,
            action="PROCUREMENT_ORDERED_SIMULATED",
            entity_type=ENTITY,
            entity_id=proposal.id,
            before=before,
            after={
                **state(proposal),
                "shipment_id": str(shipment.id),
                "expected_arrival_date": arrival.isoformat(),
            },
            actor=actor,
            scope_facility_ids={proposal.facility_id},
        )


def receive_simulated(
    session: Session,
    clock: Clock,
    policy: Policy,
    proposal_id: uuid.UUID,
    body: ProcurementReceive,
    actor: ActorContext,
) -> None:
    as_of = clock.today()
    if body.expires_on <= as_of:
        raise BusinessValidationError(
            "expires_on must be after the business date.",
            code="VALIDATION_ERROR",
        )
    if body.manufactured_on is not None and body.manufactured_on >= body.expires_on:
        raise BusinessValidationError(
            "manufactured_on must be before expires_on.",
            code="VALIDATION_ERROR",
        )
    with write_transaction(session, policy):
        proposal = lock(session, proposal_id)
        require(proposal, (ProcurementStatus.ORDERED_SIMULATED,), "receive")
        shipment = session.scalars(
            select(IncomingShipment)
            .where(IncomingShipment.procurement_proposal_id == proposal.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).one_or_none()
        if shipment is None:
            raise ConflictError(
                "The linked shipment is missing.",
                code="REVALIDATION_FAILED",
            )
        clash = session.scalar(
            select(InventoryBatch.id).where(
                InventoryBatch.facility_id == proposal.facility_id,
                InventoryBatch.medicine_id == proposal.medicine_id,
                InventoryBatch.batch_number == body.batch_number,
            )
        )
        if clash is not None:
            raise ConflictError(
                f"Batch {body.batch_number} already exists at this facility.",
                code="BATCH_IDENTITY_CONFLICT",
                details={"batch_number": body.batch_number},
            )
        before = state(proposal)
        batch = InventoryBatch(
            id=uuid.uuid4(),
            facility_id=proposal.facility_id,
            medicine_id=proposal.medicine_id,
            batch_number=body.batch_number,
            manufactured_on=body.manufactured_on,
            expires_on=body.expires_on,
            on_hand_quantity=proposal.requested_quantity,
            reserved_quantity=0,
            status=BatchStatus.AVAILABLE.value,
            source_reference=proposal.proposal_code,
        )
        session.add(batch)
        session.flush()
        session.add(
            InventoryMovement(
                id=uuid.uuid4(),
                inventory_batch_id=batch.id,
                movement_type=MovementType.PROCUREMENT_RECEIPT.value,
                quantity_delta=proposal.requested_quantity,
                reference_type=ENTITY,
                reference_id=proposal.id,
                actor_label=actor.label,
                actor_user_id=actor.user_id,
                business_date=as_of,
                created_at=clock.now(),
            )
        )
        shipment.status = ShipmentStatus.RECEIVED.value
        proposal.status = ProcurementStatus.RECEIVED_SIMULATED.value
        proposal.received_by_user_id = actor.user_id
        write_audit(
            session,
            clock,
            action="PROCUREMENT_RECEIVED_SIMULATED",
            entity_type=ENTITY,
            entity_id=proposal.id,
            before=before,
            after={
                **state(proposal),
                "inventory_batch_id": str(batch.id),
                "batch_number": body.batch_number,
                "quantity": proposal.requested_quantity,
            },
            actor=actor,
            scope_facility_ids={proposal.facility_id},
        )
