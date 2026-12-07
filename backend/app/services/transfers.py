"""Transfer workflow (DOMAIN_RULES T1-T8): validation on live data and simulated transitions.

Locking order everywhere: proposal row first, then the donor's batch rows ordered by id.
All state changes run in `write_transaction` (SET LOCAL lock_timeout, one commit).
"""

from __future__ import annotations

import dataclasses
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import Session

from app.algorithms.enums import (
    BatchStatus,
    CandidateStatus,
    CreatedSource,
    MovementType,
    ReasonCode,
    ReservationStatus,
    TransferStatus,
)
from app.algorithms.redistribution import (
    DonorInput,
    find_redistribution_options,
)
from app.algorithms.types import Policy
from app.core.clock import Clock
from app.core.demo import DEMO_OPERATOR_LABEL
from app.core.errors import (
    BusinessValidationError,
    ConflictError,
    NotFoundError,
)
from app.models import (
    AuditLog,
    Facility,
    InventoryBatch,
    InventoryMovement,
    Medicine,
    StockReservation,
    TransferItem,
    TransferProposal,
    TransportRoute,
)
from app.repositories.analytics_inputs import load_pair_inputs
from app.schemas.inventory import Reservation
from app.schemas.refs import FacilityRef, MedicineRef
from app.schemas.workflow import (
    Revalidation,
    TransferCreate,
    TransferDetail,
    TransferItemOut,
    TransferSummary,
)
from app.services.audit import audit_entry, write_audit
from app.services.locking import lock_batches, write_transaction
from app.services.redistribution import (
    _candidate_out,
    _facility_info,
    _medicine_info,
    _pair_data,
    _route_info,
)

ENTITY = "transfer_proposal"
RESERVATION_ENTITY = "stock_reservation"
ALGORITHM_VERSION = "redistribution-1.0.0"


# --- validation (T2) ---------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class FailedCheck:
    check: str
    reason_code: ReasonCode
    detail: str

    def as_dict(self) -> dict[str, str]:
        return {"check": self.check, "reason_code": self.reason_code.value, "detail": self.detail}


@dataclass(frozen=True, slots=True)
class TransferValidation:
    failed: tuple[FailedCheck, ...]
    candidate: dict[str, Any] | None  # DonorCandidateOut (json) for evidence
    route_id: uuid.UUID | None
    transport_days: int | None
    arrival_date: date | None
    summary: str

    @property
    def passed(self) -> bool:
        return not self.failed

    @property
    def reason_codes(self) -> list[str]:
        return list(dict.fromkeys(f.reason_code.value for f in self.failed))

    def error_details(self) -> dict[str, Any]:
        return {
            "reason_codes": self.reason_codes,
            "failed_checks": [f.as_dict() for f in self.failed],
        }


def validate_transfer(
    session: Session,
    as_of: date,
    policy: Policy,
    *,
    donor_id: uuid.UUID,
    recipient_id: uuid.UUID,
    medicine_id: uuid.UUID,
    horizon_days: int | None,
    items: Sequence[tuple[uuid.UUID, int]],
    released: Mapping[uuid.UUID, int] | None = None,
) -> TransferValidation:
    """T2: re-run R4 for the named donor and check every item against live data.

    `released` adds back units already reserved by this very proposal (approved revalidation).
    """
    facilities = {
        f.id: f
        for f in session.scalars(select(Facility).where(Facility.id.in_([donor_id, recipient_id])))
    }
    medicine = session.get(Medicine, medicine_id)
    if donor_id not in facilities or recipient_id not in facilities or medicine is None:
        raise NotFoundError("Facility or medicine not found.")
    if donor_id == recipient_id:
        raise BusinessValidationError(
            "Donor and recipient must be different facilities.", code="VALIDATION_ERROR"
        )
    donor, recipient = facilities[donor_id], facilities[recipient_id]

    inputs = load_pair_inputs(
        session, as_of, facility_ids=[donor_id, recipient_id], medicine_ids=[medicine_id]
    )
    donor_pair = _pair_data(inputs.get((donor_id, medicine_id)))
    if released:
        donor_pair = dataclasses.replace(
            donor_pair,
            batches=tuple(
                dataclasses.replace(
                    b, reserved=max(0, b.reserved - released[uuid.UUID(b.batch_id)])
                )
                if uuid.UUID(b.batch_id) in released
                else b
                for b in donor_pair.batches
            ),
        )
    route = session.scalars(
        select(TransportRoute).where(
            TransportRoute.from_facility_id == donor_id,
            TransportRoute.to_facility_id == recipient_id,
        )
    ).first()
    result = find_redistribution_options(
        as_of=as_of,
        recipient=_facility_info(recipient),
        recipient_data=_pair_data(inputs.get((recipient_id, medicine_id))),
        medicine=_medicine_info(medicine),
        donors=[DonorInput(_facility_info(donor), _route_info(route), donor_pair)],
        policy=policy,
        horizon_days=horizon_days,
    )

    failed: list[FailedCheck] = []

    def fail(check: str, code: ReasonCode, detail: str) -> None:
        failed.append(FailedCheck(check, code, detail))

    candidate = result.candidates[0] if result.candidates else None
    if candidate is None:
        for code in result.reason_codes:
            fail("recipient_gap", code, "The recipient has no addressable shortage or no data.")
    elif candidate.status is CandidateStatus.REJECTED:
        for code in candidate.reason_codes:
            fail("donor_candidate", code, "The donor is not feasible for this transfer.")

    states = {b.batch_id: b for b in donor_pair.batches}
    allocations = {b.batch_id: b for b in candidate.batches} if candidate else {}
    feasible = candidate is not None and candidate.status is CandidateStatus.FEASIBLE
    arrival = candidate.estimated_arrival_date if candidate else None
    seen: set[uuid.UUID] = set()
    total = 0
    for batch_id, quantity in items:
        total += quantity
        if batch_id in seen:
            fail("duplicate_item", ReasonCode.NO_ELIGIBLE_BATCH, f"Batch {batch_id} listed twice.")
            continue
        seen.add(batch_id)
        state = states.get(str(batch_id))
        if state is None:
            row = session.get(InventoryBatch, batch_id)
            if row is None:
                fail("batch_exists", ReasonCode.NO_ELIGIBLE_BATCH, f"Batch {batch_id} not found.")
            elif row.medicine_id != medicine_id:
                fail(
                    "medicine_match",
                    ReasonCode.MEDICINE_PRESENTATION_MISMATCH,
                    f"Batch {row.batch_number} belongs to a different medicine record (M3).",
                )
            else:
                fail(
                    "batch_belongs_to_donor",
                    ReasonCode.NO_ELIGIBLE_BATCH,
                    f"Batch {row.batch_number} is not held by the donor.",
                )
            continue
        label = state.batch_number
        if state.status is not BatchStatus.AVAILABLE:
            fail(
                "batch_status",
                ReasonCode(f"BATCH_{state.status.value.upper()}"),
                f"Batch {label} is {state.status.value} (B5).",
            )
        elif state.expires_on is None or state.expires_on <= as_of:
            fail("batch_expiry", ReasonCode.BATCH_EXPIRED, f"Batch {label} is expired (B1).")
        elif state.available == 0:
            fail(
                "batch_available",
                ReasonCode.STOCK_ALREADY_RESERVED,
                f"Batch {label} is fully reserved.",
            )
        elif arrival is not None and state.expires_on <= arrival + timedelta(
            days=policy.receiving_buffer_days
        ):
            fail(
                "batch_shelf_life",
                ReasonCode.BATCH_EXPIRES_BEFORE_ARRIVAL,
                f"Batch {label} expires before arrival plus the receiving buffer (B4).",
            )
        else:
            if quantity > state.available:
                fail(
                    "item_quantity",
                    ReasonCode.INSUFFICIENT_TRANSFERABLE_QUANTITY,
                    f"Batch {label}: {quantity} requested, {state.available} available.",
                )
            alloc = allocations.get(str(batch_id))
            if feasible and alloc is None:
                fail(
                    "batch_allocation",
                    ReasonCode.INSUFFICIENT_TRANSFERABLE_QUANTITY,
                    f"Batch {label} is not part of the engine allocation for this donor.",
                )
            elif alloc is not None and quantity > alloc.absorbable_units:
                fail(
                    "item_absorbable",
                    ReasonCode.RECIPIENT_CANNOT_CONSUME_BEFORE_EXPIRY,
                    f"Batch {label}: recipient can absorb {alloc.absorbable_units} units "
                    "before expiry.",
                )
    if candidate is not None and feasible:
        if total > candidate.donor_surplus:
            fail(
                "donor_surplus",
                ReasonCode.DONOR_PROTECTED_STOCK_BREACH,
                f"{total} units exceed the donor surplus of {candidate.donor_surplus} (Q7).",
            )
        elif total > candidate.transfer_quantity:
            fail(
                "transfer_quantity",
                ReasonCode.INSUFFICIENT_TRANSFERABLE_QUANTITY,
                f"{total} units exceed the maximum transferable quantity "
                f"{candidate.transfer_quantity} (recipient gap, absorbable units, donor safety).",
            )

    candidate_json: dict[str, Any] | None = None
    summary = ""
    if candidate is not None:
        out = _candidate_out(candidate, {str(f.id): f for f in facilities.values()})
        candidate_json = out.model_dump(mode="json")
        summary = (
            f"Transfer {total} {medicine.base_unit} of {medicine.name} from {donor.name} to "
            f"{recipient.name}; estimated arrival {candidate.estimated_arrival_date}. Donor "
            f"retains {candidate.donor_usable_available_before - total} usable available units "
            f"against a protected quantity of {candidate.donor_protected_quantity}; recipient "
            f"gap over the horizon is {result.recipient.recipient_gap} units."
        )
    return TransferValidation(
        failed=tuple(failed),
        candidate=candidate_json,
        route_id=uuid.UUID(candidate.route.route_id) if candidate and candidate.route else None,
        transport_days=candidate.estimated_transport_days if candidate else None,
        arrival_date=arrival,
        summary=summary,
    )


# --- helpers -----------------------------------------------------------------------------


def _next_code(session: Session, year: int) -> str:
    session.execute(select(func.pg_advisory_xact_lock(7_000_001)))
    prefix = f"TRF-{year}-"
    last = session.scalar(
        select(func.max(TransferProposal.proposal_code)).where(
            TransferProposal.proposal_code.like(f"{prefix}%")
        )
    )
    seq = int(last.rsplit("-", 1)[1]) + 1 if last else 1
    return f"{prefix}{seq:04d}"


def _lock_proposal(session: Session, proposal_id: uuid.UUID) -> TransferProposal:
    row = session.scalars(
        select(TransferProposal)
        .where(TransferProposal.id == proposal_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one_or_none()
    if row is None:
        raise NotFoundError("Transfer proposal not found.")
    return row


def _require(p: TransferProposal, allowed: tuple[TransferStatus, ...], action: str) -> None:
    if p.status not in {s.value for s in allowed}:
        raise ConflictError(
            f"Cannot {action} a transfer in status '{p.status}' (T1).",
            details={
                "current_status": p.status,
                "allowed_from": [s.value for s in allowed],
                "action": action,
            },
        )


def _items(p: TransferProposal) -> list[tuple[uuid.UUID, int]]:
    return [(i.inventory_batch_id, i.quantity) for i in p.items]


def _active_reservations(session: Session, proposal_id: uuid.UUID) -> list[StockReservation]:
    return list(
        session.scalars(
            select(StockReservation)
            .where(
                StockReservation.transfer_proposal_id == proposal_id,
                StockReservation.status == ReservationStatus.ACTIVE.value,
            )
            .order_by(StockReservation.inventory_batch_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    )


def _horizon(p: TransferProposal, policy: Policy) -> int:
    value = p.evidence.get("horizon_days") if isinstance(p.evidence, dict) else None
    return int(value) if isinstance(value, int) else policy.redistribution_horizon_days


def _validate_stored(
    session: Session,
    as_of: date,
    policy: Policy,
    p: TransferProposal,
    released: Mapping[uuid.UUID, int] | None = None,
) -> TransferValidation:
    return validate_transfer(
        session,
        as_of,
        policy,
        donor_id=p.donor_facility_id,
        recipient_id=p.recipient_facility_id,
        medicine_id=p.medicine_id,
        horizon_days=_horizon(p, policy),
        items=_items(p),
        released=released,
    )


def _state(p: TransferProposal) -> dict[str, Any]:
    return {"status": p.status, "proposal_code": p.proposal_code}


def _movement(
    session: Session,
    clock: Clock,
    batch: InventoryBatch,
    kind: MovementType,
    delta: int,
    p: TransferProposal,
    as_of: date,
) -> None:
    session.add(
        InventoryMovement(
            id=uuid.uuid4(),
            inventory_batch_id=batch.id,
            movement_type=kind.value,
            quantity_delta=delta,
            reference_type=ENTITY,
            reference_id=p.id,
            actor_label=DEMO_OPERATOR_LABEL,
            business_date=as_of,
            created_at=clock.now(),
        )
    )


# --- create ------------------------------------------------------------------------------


def create_transfer(
    session: Session, clock: Clock, policy: Policy, body: TransferCreate
) -> uuid.UUID:
    as_of = clock.today()
    with write_transaction(session, policy):
        horizon = body.horizon_days or policy.redistribution_horizon_days
        v = validate_transfer(
            session,
            as_of,
            policy,
            donor_id=body.donor_facility_id,
            recipient_id=body.recipient_facility_id,
            medicine_id=body.medicine_id,
            horizon_days=horizon,
            items=[(i.inventory_batch_id, i.quantity) for i in body.items],
        )
        if not v.passed or v.candidate is None or v.route_id is None or v.arrival_date is None:
            raise BusinessValidationError(
                "The transfer proposal does not pass validation on live data.",
                details=v.error_details(),
            )
        batches = {
            b.id: b
            for b in session.scalars(
                select(InventoryBatch).where(
                    InventoryBatch.id.in_([i.inventory_batch_id for i in body.items])
                )
            )
        }
        pid = uuid.uuid4()
        proposal = TransferProposal(
            id=pid,
            proposal_code=_next_code(session, as_of.year),
            donor_facility_id=body.donor_facility_id,
            recipient_facility_id=body.recipient_facility_id,
            medicine_id=body.medicine_id,
            route_id=v.route_id,
            status=TransferStatus.PROPOSED.value,
            proposed_quantity=sum(i.quantity for i in body.items),
            estimated_transport_days=v.transport_days or 0,
            proposed_arrival_date=v.arrival_date,
            decision_summary=v.summary,
            evidence={**v.candidate, "horizon_days": horizon},
            notes=body.notes or None,
            algorithm_version=ALGORITHM_VERSION,
            created_source=CreatedSource.DEMO_UI.value,
        )
        session.add(proposal)
        session.flush()
        for item in sorted(body.items, key=lambda i: str(i.inventory_batch_id)):
            session.add(
                TransferItem(
                    id=uuid.uuid4(),
                    transfer_proposal_id=pid,
                    inventory_batch_id=item.inventory_batch_id,
                    quantity=item.quantity,
                    expiry_date_at_proposal=batches[item.inventory_batch_id].expires_on,
                )
            )
        write_audit(
            session,
            clock,
            action="TRANSFER_PROPOSED",
            entity_type=ENTITY,
            entity_id=pid,
            before=None,
            after={
                "status": "proposed",
                "proposal_code": proposal.proposal_code,
                "quantity": proposal.proposed_quantity,
                "items": [
                    {"inventory_batch_id": str(i.inventory_batch_id), "quantity": i.quantity}
                    for i in body.items
                ],
            },
            reason=body.notes or None,
        )
    return pid


# --- transitions -------------------------------------------------------------------------


def approve_transfer(
    session: Session, clock: Clock, policy: Policy, proposal_id: uuid.UUID, comment: str | None
) -> None:
    as_of = clock.today()
    with write_transaction(session, policy):
        p = _lock_proposal(session, proposal_id)
        _require(p, (TransferStatus.PROPOSED,), "approve")
        batches = {
            b.id: b
            for b in lock_batches(
                session, facility_id=p.donor_facility_id, medicine_id=p.medicine_id
            )
        }
        v = _validate_stored(session, as_of, policy, p)
        if not v.passed:
            raise ConflictError(
                "Revalidation on current data failed; the proposal was not approved.",
                code="REVALIDATION_FAILED",
                details=v.error_details(),
            )
        before = _state(p)
        now = clock.now()
        created: list[StockReservation] = []
        for item in p.items:
            batch = batches[item.inventory_batch_id]
            batch.reserved_quantity += item.quantity
            reservation = StockReservation(
                id=uuid.uuid4(),
                inventory_batch_id=batch.id,
                transfer_proposal_id=p.id,
                quantity=item.quantity,
                status=ReservationStatus.ACTIVE.value,
                created_at=now,
            )
            session.add(reservation)
            created.append(reservation)
        p.status = TransferStatus.APPROVED.value
        p.reviewed_by_label = DEMO_OPERATOR_LABEL
        p.reviewed_at = now
        write_audit(
            session,
            clock,
            action="TRANSFER_APPROVED",
            entity_type=ENTITY,
            entity_id=p.id,
            before=before,
            after={**_state(p), "reserved_quantity": p.proposed_quantity},
            reason=comment or None,
        )
        for r in created:
            write_audit(
                session,
                clock,
                action="RESERVATION_CREATED",
                entity_type=RESERVATION_ENTITY,
                entity_id=r.id,
                before=None,
                after={
                    "status": "active",
                    "quantity": r.quantity,
                    "inventory_batch_id": str(r.inventory_batch_id),
                    "transfer_proposal_id": str(p.id),
                },
            )


def reject_transfer(
    session: Session, clock: Clock, policy: Policy, proposal_id: uuid.UUID, reason: str
) -> None:
    with write_transaction(session, policy):
        p = _lock_proposal(session, proposal_id)
        _require(p, (TransferStatus.PROPOSED,), "reject")
        before = _state(p)
        p.status = TransferStatus.REJECTED.value
        p.status_reason = reason
        p.reviewed_by_label = DEMO_OPERATOR_LABEL
        p.reviewed_at = clock.now()
        write_audit(
            session,
            clock,
            action="TRANSFER_REJECTED",
            entity_type=ENTITY,
            entity_id=p.id,
            before=before,
            after=_state(p),
            reason=reason,
        )


def cancel_transfer(
    session: Session, clock: Clock, policy: Policy, proposal_id: uuid.UUID, reason: str
) -> None:
    with write_transaction(session, policy):
        p = _lock_proposal(session, proposal_id)
        _require(p, (TransferStatus.PROPOSED, TransferStatus.APPROVED), "cancel")
        before = _state(p)
        released: list[StockReservation] = []
        if p.status == TransferStatus.APPROVED.value:
            lock_batches(session, facility_id=p.donor_facility_id, medicine_id=p.medicine_id)
            now = clock.now()
            for r in _active_reservations(session, p.id):
                batch = session.get(InventoryBatch, r.inventory_batch_id)
                assert batch is not None  # noqa: S101 - FK guarantees it
                batch.reserved_quantity -= r.quantity
                r.status = ReservationStatus.RELEASED.value
                r.released_at = now
                released.append(r)
        p.status = TransferStatus.CANCELLED.value
        p.status_reason = reason
        write_audit(
            session,
            clock,
            action="TRANSFER_CANCELLED",
            entity_type=ENTITY,
            entity_id=p.id,
            before=before,
            after=_state(p),
            reason=reason,
        )
        for r in released:
            write_audit(
                session,
                clock,
                action="RESERVATION_RELEASED",
                entity_type=RESERVATION_ENTITY,
                entity_id=r.id,
                before={"status": "active", "quantity": r.quantity},
                after={"status": "released", "quantity": r.quantity},
                reason=reason,
            )


def dispatch_transfer(
    session: Session, clock: Clock, policy: Policy, proposal_id: uuid.UUID
) -> None:
    as_of = clock.today()
    with write_transaction(session, policy):
        p = _lock_proposal(session, proposal_id)
        _require(p, (TransferStatus.APPROVED,), "dispatch")
        batches = {
            b.id: b
            for b in lock_batches(
                session, facility_id=p.donor_facility_id, medicine_id=p.medicine_id
            )
        }
        reservations = {r.inventory_batch_id: r for r in _active_reservations(session, p.id)}
        failed: list[FailedCheck] = []
        for item in p.items:
            batch = batches[item.inventory_batch_id]
            if batch.status != BatchStatus.AVAILABLE.value:
                failed.append(
                    FailedCheck(
                        "batch_status",
                        ReasonCode(f"BATCH_{batch.status.upper()}"),
                        f"Batch {batch.batch_number} is {batch.status}.",
                    )
                )
            elif batch.expires_on <= as_of:
                failed.append(
                    FailedCheck(
                        "batch_expiry",
                        ReasonCode.BATCH_EXPIRED,
                        f"Batch {batch.batch_number} is expired.",
                    )
                )
            elif (
                item.inventory_batch_id not in reservations
                or batch.on_hand_quantity < item.quantity
            ):
                failed.append(
                    FailedCheck(
                        "reservation",
                        ReasonCode.STOCK_ALREADY_RESERVED,
                        f"Batch {batch.batch_number} no longer holds the reserved units.",
                    )
                )
        if failed:
            v = TransferValidation(tuple(failed), None, None, None, None, "")
            raise ConflictError(
                "Dispatch revalidation failed; the transfer stays approved.",
                code="REVALIDATION_FAILED",
                details=v.error_details(),
            )
        route = session.get(TransportRoute, p.route_id)
        assert route is not None  # noqa: S101 - FK guarantees it
        before = _state(p)
        now = clock.now()
        for item in p.items:
            batch = batches[item.inventory_batch_id]
            batch.on_hand_quantity -= item.quantity
            batch.reserved_quantity -= item.quantity
            _movement(
                session, clock, batch, MovementType.TRANSFER_DISPATCH, -item.quantity, p, as_of
            )
        p.status = TransferStatus.DISPATCHED_SIMULATED.value
        p.dispatched_at = now
        p.expected_arrival_date = as_of + timedelta(days=route.transit_days)
        write_audit(
            session,
            clock,
            action="TRANSFER_DISPATCHED_SIMULATED",
            entity_type=ENTITY,
            entity_id=p.id,
            before=before,
            after={**_state(p), "expected_arrival_date": p.expected_arrival_date.isoformat()},
        )
        for r in reservations.values():
            r.status = ReservationStatus.CONSUMED.value
            r.released_at = now
            write_audit(
                session,
                clock,
                action="RESERVATION_CONSUMED",
                entity_type=RESERVATION_ENTITY,
                entity_id=r.id,
                before={"status": "active", "quantity": r.quantity},
                after={"status": "consumed", "quantity": r.quantity},
            )


def receive_transfer(
    session: Session, clock: Clock, policy: Policy, proposal_id: uuid.UUID
) -> None:
    as_of = clock.today()
    with write_transaction(session, policy):
        p = _lock_proposal(session, proposal_id)
        _require(p, (TransferStatus.DISPATCHED_SIMULATED,), "receive")
        donor_batches = {
            b.id: b
            for b in session.scalars(
                select(InventoryBatch).where(
                    InventoryBatch.id.in_([i.inventory_batch_id for i in p.items])
                )
            )
        }
        numbers = [donor_batches[i.inventory_batch_id].batch_number for i in p.items]
        existing = {
            b.batch_number: b
            for b in session.scalars(
                select(InventoryBatch)
                .where(
                    InventoryBatch.facility_id == p.recipient_facility_id,
                    InventoryBatch.medicine_id == p.medicine_id,
                    InventoryBatch.batch_number.in_(numbers),
                )
                .order_by(InventoryBatch.id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        }
        for item in p.items:
            src = donor_batches[item.inventory_batch_id]
            match = existing.get(src.batch_number)
            if match is not None and match.expires_on != src.expires_on:
                raise ConflictError(
                    f"Recipient batch {src.batch_number} has a different expiry date (T7).",
                    code="BATCH_IDENTITY_CONFLICT",
                    details={"batch_number": src.batch_number},
                )
        before = _state(p)
        received: list[dict[str, Any]] = []
        for item in p.items:
            src = donor_batches[item.inventory_batch_id]
            target = existing.get(src.batch_number)
            if target is None:
                target = InventoryBatch(
                    id=uuid.uuid4(),
                    facility_id=p.recipient_facility_id,
                    medicine_id=p.medicine_id,
                    batch_number=src.batch_number,
                    manufactured_on=src.manufactured_on,
                    expires_on=src.expires_on,
                    on_hand_quantity=item.quantity,
                    reserved_quantity=0,
                    status=BatchStatus.AVAILABLE.value,
                    source_reference=p.proposal_code,
                )
                session.add(target)
                session.flush()
            else:
                target.on_hand_quantity += item.quantity
            _movement(
                session, clock, target, MovementType.TRANSFER_RECEIPT, item.quantity, p, as_of
            )
            received.append({"inventory_batch_id": str(target.id), "quantity": item.quantity})
        p.status = TransferStatus.RECEIVED_SIMULATED.value
        p.received_at = clock.now()
        write_audit(
            session,
            clock,
            action="TRANSFER_RECEIVED_SIMULATED",
            entity_type=ENTITY,
            entity_id=p.id,
            before=before,
            after={**_state(p), "received": received},
        )


# --- read side ---------------------------------------------------------------------------


def _summary(
    p: TransferProposal,
    facilities: Mapping[uuid.UUID, FacilityRef],
    medicines: Mapping[uuid.UUID, MedicineRef],
) -> dict[str, Any]:
    return {
        "id": p.id,
        "proposal_code": p.proposal_code,
        "donor": facilities[p.donor_facility_id],
        "recipient": facilities[p.recipient_facility_id],
        "medicine": medicines[p.medicine_id],
        "status": TransferStatus(p.status),
        "proposed_quantity": p.proposed_quantity,
        "estimated_transport_days": p.estimated_transport_days,
        "proposed_arrival_date": p.proposed_arrival_date,
        "expected_arrival_date": p.expected_arrival_date,
        "created_source": CreatedSource(p.created_source),
        "created_at": p.created_at,
        "reviewed_by_label": p.reviewed_by_label,
        "reviewed_at": p.reviewed_at,
    }


def transfer_summary(
    p: TransferProposal,
    facilities: Mapping[uuid.UUID, FacilityRef],
    medicines: Mapping[uuid.UUID, MedicineRef],
) -> TransferSummary:
    return TransferSummary(**_summary(p, facilities, medicines))


def transfer_detail(
    session: Session,
    clock: Clock,
    policy: Policy,
    proposal_id: uuid.UUID,
    facilities: Mapping[uuid.UUID, FacilityRef],
    medicines: Mapping[uuid.UUID, MedicineRef],
) -> TransferDetail:
    p = session.get(TransferProposal, proposal_id, populate_existing=True)
    if p is None:
        raise NotFoundError("Transfer proposal not found.")
    batch_numbers = {
        b.id: b.batch_number
        for b in session.scalars(
            select(InventoryBatch).where(
                InventoryBatch.id.in_([i.inventory_batch_id for i in p.items])
            )
        )
    }
    reservations = list(
        session.scalars(
            select(StockReservation)
            .where(StockReservation.transfer_proposal_id == p.id)
            .order_by(StockReservation.created_at, StockReservation.id)
        )
    )
    reservation_ids = [r.id for r in reservations]
    history_filter: ColumnElement[bool] = (AuditLog.entity_type == ENTITY) & (
        AuditLog.entity_id == p.id
    )
    if reservation_ids:
        history_filter = or_(
            history_filter,
            (AuditLog.entity_type == RESERVATION_ENTITY) & AuditLog.entity_id.in_(reservation_ids),
        )
    history = session.scalars(
        select(AuditLog).where(history_filter).order_by(AuditLog.created_at, AuditLog.id)
    )
    revalidation: Revalidation | None = None
    if p.status in (TransferStatus.PROPOSED.value, TransferStatus.APPROVED.value):
        released = (
            {r.inventory_batch_id: r.quantity for r in reservations if r.status == "active"}
            if p.status == TransferStatus.APPROVED.value
            else None
        )
        v = _validate_stored(session, clock.today(), policy, p, released)
        revalidation = Revalidation(
            checked_at=clock.now(), passed=v.passed, reason_codes=v.reason_codes
        )
    return TransferDetail(
        **_summary(p, facilities, medicines),
        items=[
            TransferItemOut(
                id=i.id,
                inventory_batch_id=i.inventory_batch_id,
                batch_number=batch_numbers.get(i.inventory_batch_id, ""),
                quantity=i.quantity,
                expiry_date_at_proposal=i.expiry_date_at_proposal,
            )
            for i in p.items
        ],
        decision_summary=p.decision_summary,
        evidence=p.evidence,
        algorithm_version=p.algorithm_version,
        notes=p.notes,
        status_reason=p.status_reason,
        reservations=[
            Reservation(
                id=r.id,
                transfer_proposal_id=r.transfer_proposal_id,
                proposal_code=p.proposal_code,
                quantity=r.quantity,
                status=ReservationStatus(r.status),
                created_at=r.created_at,
                released_at=r.released_at,
            )
            for r in reservations
        ],
        history=[audit_entry(a) for a in history],
        revalidation=revalidation,
    )
