"""Procurement workflow (DOMAIN_RULES PW1-PW6): proposals, simulated order and receipt."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.algorithms.enums import (
    AlgorithmVersion,
    BatchStatus,
    CreatedSource,
    MovementType,
    ProcurementStatus,
    ReasonCode,
    ShipmentStatus,
)
from app.algorithms.forecasting import select_supplier_option
from app.algorithms.types import Policy, SupplierOption
from app.core.clock import Clock
from app.core.demo import DEMO_OPERATOR_LABEL
from app.core.errors import BusinessValidationError, ConflictError, NotFoundError
from app.models import (
    AuditLog,
    IncomingShipment,
    InventoryBatch,
    InventoryMovement,
    ProcurementProposal,
    Supplier,
)
from app.repositories.analytics_inputs import load_pair_inputs
from app.schemas.procurement import ProcurementRecommendationOut, SupplierRef
from app.schemas.refs import FacilityRef, MedicineRef, WarningItem
from app.schemas.workflow import ProcurementCreate, ProcurementProposalOut, ProcurementReceive
from app.services.audit import audit_entry, write_audit
from app.services.locking import write_transaction
from app.services.procurement import procurement_rows

ENTITY = "procurement_proposal"


def _next_code(session: Session, year: int) -> str:
    session.execute(select(func.pg_advisory_xact_lock(7_000_002)))
    prefix = f"PRO-{year}-"
    last = session.scalar(
        select(func.max(ProcurementProposal.proposal_code)).where(
            ProcurementProposal.proposal_code.like(f"{prefix}%")
        )
    )
    seq = int(last.rsplit("-", 1)[1]) + 1 if last else 1
    return f"{prefix}{seq:04d}"


def _lock(session: Session, proposal_id: uuid.UUID) -> ProcurementProposal:
    row = session.scalars(
        select(ProcurementProposal)
        .where(ProcurementProposal.id == proposal_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one_or_none()
    if row is None:
        raise NotFoundError("Procurement proposal not found.")
    return row


def _require(p: ProcurementProposal, allowed: tuple[ProcurementStatus, ...], action: str) -> None:
    if p.status not in {s.value for s in allowed}:
        raise ConflictError(
            f"Cannot {action} a procurement proposal in status '{p.status}' (PW1).",
            details={
                "current_status": p.status,
                "allowed_from": [s.value for s in allowed],
                "action": action,
            },
        )


def _state(p: ProcurementProposal) -> dict[str, Any]:
    return {"status": p.status, "proposal_code": p.proposal_code}


def _supplier_option(
    options: tuple[SupplierOption, ...], supplier_id: uuid.UUID, as_of: Any
) -> SupplierOption | None:
    return select_supplier_option([o for o in options if o.supplier_id == str(supplier_id)], as_of)


def create_proposal(
    session: Session,
    clock: Clock,
    policy: Policy,
    body: ProcurementCreate,
    facilities: Mapping[uuid.UUID, FacilityRef],
    medicines: Mapping[uuid.UUID, MedicineRef],
) -> uuid.UUID:
    as_of = clock.today()
    if body.facility_id not in facilities or body.medicine_id not in medicines:
        raise NotFoundError("Facility or medicine not found.")
    with write_transaction(session, policy):
        rows, _ = procurement_rows(
            session,
            as_of,
            policy,
            dict(facilities),
            dict(medicines),
            facility_ids=[body.facility_id],
            medicine_ids=[body.medicine_id],
        )
        if not rows:
            raise BusinessValidationError(
                "No inventory or demand data exists for this facility and medicine.",
                details={
                    "reason_codes": [ReasonCode.DATA_INSUFFICIENT.value],
                    "failed_checks": [
                        {
                            "check": "pair_data",
                            "reason_code": ReasonCode.DATA_INSUFFICIENT.value,
                            "detail": "No batches or consumption records for this pair.",
                        }
                    ],
                },
            )
        rec = rows[0]
        supplier: SupplierRef | None = rec.supplier
        lead_time = rec.lead_time_days if rec.supplier is not None else None
        if body.supplier_id is not None:
            sup = session.get(Supplier, body.supplier_id)
            if sup is None:
                raise NotFoundError("Supplier not found.")
            inputs = load_pair_inputs(
                session, as_of, facility_ids=[body.facility_id], medicine_ids=[body.medicine_id]
            )
            pair = inputs.get((body.facility_id, body.medicine_id))
            option = _supplier_option(pair.supplier_options if pair else (), sup.id, as_of)
            if option is None:
                raise BusinessValidationError(
                    "The supplier has no active lead-time option for this facility and medicine.",
                    details={
                        "reason_codes": [ReasonCode.LEAD_TIME_UNKNOWN.value],
                        "failed_checks": [
                            {
                                "check": "supplier_option",
                                "reason_code": ReasonCode.LEAD_TIME_UNKNOWN.value,
                                "detail": f"Supplier {sup.code} has no valid lead time (L1).",
                            }
                        ],
                    },
                )
            supplier = SupplierRef(id=sup.id, code=sup.code, name=sup.name)
            lead_time = option.lead_time_days
        evidence = rec
        if (
            rec.suggested_order_quantity is not None
            and body.quantity != rec.suggested_order_quantity
        ):
            evidence = rec.model_copy(
                update={
                    "warnings": [
                        *rec.warnings,
                        WarningItem(
                            code=ReasonCode.QUANTITY_DIFFERS_FROM_RECOMMENDATION.value,
                            message=(
                                f"Requested {body.quantity} differs from the suggested "
                                f"{rec.suggested_order_quantity}."
                            ),
                        ),
                    ]
                }
            )
        med = medicines[body.medicine_id]
        fac = facilities[body.facility_id]
        suggested = (
            "n/a" if rec.suggested_order_quantity is None else str(rec.suggested_order_quantity)
        )
        summary = (
            f"Request {body.quantity} {med.base_unit} of {med.name} for {fac.name}. "
            f"Engine status: {rec.recommendation_status.value}; suggested "
            f"{suggested}."
        )
        if body.justification:
            summary += f" Justification: {body.justification}"
        pid = uuid.uuid4()
        proposal = ProcurementProposal(
            id=pid,
            proposal_code=_next_code(session, as_of.year),
            facility_id=body.facility_id,
            medicine_id=body.medicine_id,
            requested_quantity=body.quantity,
            recommended_quantity=rec.suggested_order_quantity,
            supplier_id=supplier.id if supplier else None,
            estimated_lead_time_days=lead_time,
            status=ProcurementStatus.PROPOSED.value,
            reason_summary=summary,
            evidence=evidence.model_dump(mode="json"),
            algorithm_version=AlgorithmVersion.PROCUREMENT.value,
            created_source=CreatedSource.DEMO_UI.value,
        )
        session.add(proposal)
        write_audit(
            session,
            clock,
            action="PROCUREMENT_PROPOSED",
            entity_type=ENTITY,
            entity_id=pid,
            before=None,
            after={
                "status": "proposed",
                "proposal_code": proposal.proposal_code,
                "requested_quantity": body.quantity,
                "recommended_quantity": rec.suggested_order_quantity,
            },
            reason=body.justification or None,
        )
    return pid


def _simple(
    session: Session,
    clock: Clock,
    policy: Policy,
    proposal_id: uuid.UUID,
    *,
    allowed: tuple[ProcurementStatus, ...],
    target: ProcurementStatus,
    action: str,
    audit_action: str,
    reason: str | None,
    review: bool,
) -> None:
    with write_transaction(session, policy):
        p = _lock(session, proposal_id)
        _require(p, allowed, action)
        before = _state(p)
        p.status = target.value
        if reason and target in (ProcurementStatus.REJECTED, ProcurementStatus.CANCELLED):
            p.status_reason = reason
        if review:
            p.reviewed_by_label = DEMO_OPERATOR_LABEL
            p.reviewed_at = clock.now()
        write_audit(
            session,
            clock,
            action=audit_action,
            entity_type=ENTITY,
            entity_id=p.id,
            before=before,
            after=_state(p),
            reason=reason,
        )


def approve(
    session: Session, clock: Clock, policy: Policy, proposal_id: uuid.UUID, comment: str | None
) -> None:
    _simple(
        session,
        clock,
        policy,
        proposal_id,
        allowed=(ProcurementStatus.PROPOSED,),
        target=ProcurementStatus.APPROVED,
        action="approve",
        audit_action="PROCUREMENT_APPROVED",
        reason=comment or None,
        review=True,
    )


def reject(
    session: Session, clock: Clock, policy: Policy, proposal_id: uuid.UUID, reason: str
) -> None:
    _simple(
        session,
        clock,
        policy,
        proposal_id,
        allowed=(ProcurementStatus.PROPOSED,),
        target=ProcurementStatus.REJECTED,
        action="reject",
        audit_action="PROCUREMENT_REJECTED",
        reason=reason,
        review=True,
    )


def cancel(
    session: Session, clock: Clock, policy: Policy, proposal_id: uuid.UUID, reason: str
) -> None:
    _simple(
        session,
        clock,
        policy,
        proposal_id,
        allowed=(ProcurementStatus.PROPOSED, ProcurementStatus.APPROVED),
        target=ProcurementStatus.CANCELLED,
        action="cancel",
        audit_action="PROCUREMENT_CANCELLED",
        reason=reason,
        review=False,
    )


def order_simulated(session: Session, clock: Clock, policy: Policy, proposal_id: uuid.UUID) -> None:
    as_of = clock.today()
    with write_transaction(session, policy):
        p = _lock(session, proposal_id)
        _require(p, (ProcurementStatus.APPROVED,), "order")
        option: SupplierOption | None = None
        if p.supplier_id is not None:
            inputs = load_pair_inputs(
                session, as_of, facility_ids=[p.facility_id], medicine_ids=[p.medicine_id]
            )
            pair = inputs.get((p.facility_id, p.medicine_id))
            option = _supplier_option(pair.supplier_options if pair else (), p.supplier_id, as_of)
        if p.supplier_id is None or option is None:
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
        before = _state(p)
        arrival = as_of + timedelta(days=option.lead_time_days)
        shipment = IncomingShipment(
            id=uuid.uuid4(),
            supplier_id=p.supplier_id,
            facility_id=p.facility_id,
            medicine_id=p.medicine_id,
            quantity=p.requested_quantity,
            expected_arrival_date=arrival,
            status=ShipmentStatus.CONFIRMED.value,
            reference_code=p.proposal_code,
            procurement_proposal_id=p.id,
        )
        session.add(shipment)
        p.status = ProcurementStatus.ORDERED_SIMULATED.value
        p.estimated_lead_time_days = option.lead_time_days
        write_audit(
            session,
            clock,
            action="PROCUREMENT_ORDERED_SIMULATED",
            entity_type=ENTITY,
            entity_id=p.id,
            before=before,
            after={
                **_state(p),
                "shipment_id": str(shipment.id),
                "expected_arrival_date": arrival.isoformat(),
            },
        )


def receive_simulated(
    session: Session,
    clock: Clock,
    policy: Policy,
    proposal_id: uuid.UUID,
    body: ProcurementReceive,
) -> None:
    as_of = clock.today()
    if body.expires_on <= as_of:
        raise BusinessValidationError(
            "expires_on must be after the business date.", code="VALIDATION_ERROR"
        )
    if body.manufactured_on is not None and body.manufactured_on >= body.expires_on:
        raise BusinessValidationError(
            "manufactured_on must be before expires_on.", code="VALIDATION_ERROR"
        )
    with write_transaction(session, policy):
        p = _lock(session, proposal_id)
        _require(p, (ProcurementStatus.ORDERED_SIMULATED,), "receive")
        shipment = session.scalars(
            select(IncomingShipment)
            .where(IncomingShipment.procurement_proposal_id == p.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).one_or_none()
        if shipment is None:
            raise ConflictError("The linked shipment is missing.", code="REVALIDATION_FAILED")
        clash = session.scalar(
            select(InventoryBatch.id).where(
                InventoryBatch.facility_id == p.facility_id,
                InventoryBatch.medicine_id == p.medicine_id,
                InventoryBatch.batch_number == body.batch_number,
            )
        )
        if clash is not None:
            raise ConflictError(
                f"Batch {body.batch_number} already exists at this facility.",
                code="BATCH_IDENTITY_CONFLICT",
                details={"batch_number": body.batch_number},
            )
        before = _state(p)
        batch = InventoryBatch(
            id=uuid.uuid4(),
            facility_id=p.facility_id,
            medicine_id=p.medicine_id,
            batch_number=body.batch_number,
            manufactured_on=body.manufactured_on,
            expires_on=body.expires_on,
            on_hand_quantity=p.requested_quantity,
            reserved_quantity=0,
            status=BatchStatus.AVAILABLE.value,
            source_reference=p.proposal_code,
        )
        session.add(batch)
        session.flush()
        session.add(
            InventoryMovement(
                id=uuid.uuid4(),
                inventory_batch_id=batch.id,
                movement_type=MovementType.PROCUREMENT_RECEIPT.value,
                quantity_delta=p.requested_quantity,
                reference_type=ENTITY,
                reference_id=p.id,
                actor_label=DEMO_OPERATOR_LABEL,
                business_date=as_of,
                created_at=clock.now(),
            )
        )
        shipment.status = ShipmentStatus.RECEIVED.value
        p.status = ProcurementStatus.RECEIVED_SIMULATED.value
        write_audit(
            session,
            clock,
            action="PROCUREMENT_RECEIVED_SIMULATED",
            entity_type=ENTITY,
            entity_id=p.id,
            before=before,
            after={
                **_state(p),
                "inventory_batch_id": str(batch.id),
                "batch_number": body.batch_number,
                "quantity": p.requested_quantity,
            },
        )


# --- read side ---------------------------------------------------------------------------


def _out(
    session: Session,
    p: ProcurementProposal,
    facilities: Mapping[uuid.UUID, FacilityRef],
    medicines: Mapping[uuid.UUID, MedicineRef],
    *,
    with_history: bool,
) -> ProcurementProposalOut:
    supplier: SupplierRef | None = None
    if p.supplier_id is not None:
        s = session.get(Supplier, p.supplier_id)
        if s is not None:
            supplier = SupplierRef(id=s.id, code=s.code, name=s.name)
    shipment_id = session.scalar(
        select(IncomingShipment.id).where(IncomingShipment.procurement_proposal_id == p.id)
    )
    history: list[AuditLog] = (
        list(
            session.scalars(
                select(AuditLog)
                .where(AuditLog.entity_type == ENTITY, AuditLog.entity_id == p.id)
                .order_by(AuditLog.created_at, AuditLog.id)
            )
        )
        if with_history
        else []
    )
    evidence: ProcurementRecommendationOut | dict[str, Any]
    try:
        evidence = ProcurementRecommendationOut.model_validate(p.evidence)
    except ValueError:
        evidence = p.evidence
    return ProcurementProposalOut(
        id=p.id,
        proposal_code=p.proposal_code,
        facility=facilities[p.facility_id],
        medicine=medicines[p.medicine_id],
        status=ProcurementStatus(p.status),
        requested_quantity=p.requested_quantity,
        recommended_quantity=p.recommended_quantity,
        supplier=supplier,
        estimated_lead_time_days=p.estimated_lead_time_days,
        reason_summary=p.reason_summary,
        evidence=evidence,
        shipment_id=shipment_id,
        created_source=CreatedSource(p.created_source),
        created_at=p.created_at,
        reviewed_by_label=p.reviewed_by_label,
        reviewed_at=p.reviewed_at,
        status_reason=p.status_reason,
        history=[audit_entry(a) for a in history],
    )


def proposal_detail(
    session: Session,
    proposal_id: uuid.UUID,
    facilities: Mapping[uuid.UUID, FacilityRef],
    medicines: Mapping[uuid.UUID, MedicineRef],
) -> ProcurementProposalOut:
    p = session.get(ProcurementProposal, proposal_id, populate_existing=True)
    if p is None:
        raise NotFoundError("Procurement proposal not found.")
    return _out(session, p, facilities, medicines, with_history=True)


def proposal_rows(
    session: Session,
    proposals: list[ProcurementProposal],
    facilities: Mapping[uuid.UUID, FacilityRef],
    medicines: Mapping[uuid.UUID, MedicineRef],
) -> list[ProcurementProposalOut]:
    return [_out(session, p, facilities, medicines, with_history=True) for p in proposals]
