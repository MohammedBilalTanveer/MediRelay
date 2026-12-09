"""Seed deterministic transfer history, reservations, movements and audit rows."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from app.algorithms.enums import (
    ActorType,
    BatchStatus,
    CreatedSource,
    MovementType,
    ReservationStatus,
    TransferStatus,
)
from app.core.demo import DEMO_OPERATOR_LABEL, SEED_ACTOR_LABEL
from app.seed import catalog, scenarios
from app.seed.plan import (
    DISPATCH_HANDLING_DAYS,
    OPENING_BALANCE_DAYS_AGO,
    SEED_ALGORITHM_VERSION,
    SeedContext,
    batch_key,
    seed_id,
)


def _day(context: SeedContext, offset: int) -> date:
    return context.business_date + timedelta(days=offset)


def _at(context: SeedContext, days_ago: int, hour: int) -> datetime:
    return datetime.combine(_day(context, -days_ago), time(hour), tzinfo=UTC)


def _route_transit(origin: str, destination: str) -> int:
    km = catalog.DISTANCES_KM[frozenset((origin, destination))]
    return catalog.transit_days_for(km)


def build_history(context: SeedContext) -> None:
    dispatched: dict[str, int] = {}
    for spec in scenarios.TRANSFERS:
        donor_key = batch_key(spec.donor, spec.medicine, spec.donor_batch_key)
        if spec.dispatched_days_ago is not None:
            dispatched[donor_key] = dispatched.get(donor_key, 0) + spec.quantity
    opening_date = _day(context, -OPENING_BALANCE_DAYS_AGO)
    for key, row in context.plan.batch_rows.items():
        _movement(
            context,
            row["id"],
            MovementType.OPENING_BALANCE,
            row["on_hand_quantity"] + dispatched.get(key, 0),
            opening_date,
            None,
            None,
            None,
            f"opening|{key}",
        )
    for spec in scenarios.TRANSFERS:
        _transfer(context, spec)
    for event in scenarios.BATCH_STATUS_EVENTS:
        row = context.plan.batch_rows[batch_key(event.facility, event.medicine, event.batch_key)]
        _audit(
            context,
            "BATCH_STATUS_CHANGED",
            "inventory_batch",
            row["id"],
            {"status": BatchStatus.AVAILABLE.value},
            {"status": event.new_status.value},
            event.reason,
            _at(context, event.days_ago, 11),
        )


def _transfer(context: SeedContext, spec: scenarios.TransferSpec) -> None:
    plan = context.plan
    donor_row = plan.batch_rows[batch_key(spec.donor, spec.medicine, spec.donor_batch_key)]
    transit = _route_transit(spec.donor, spec.recipient)
    transfer_id = seed_id("transfer", spec.code)
    created_at = _at(context, spec.created_days_ago, 9)
    status = spec.status
    reviewed_at = (
        _at(context, spec.reviewed_days_ago, 10) if spec.reviewed_days_ago is not None else None
    )
    dispatched_at = (
        _at(context, spec.dispatched_days_ago, 8) if spec.dispatched_days_ago is not None else None
    )
    received_at = (
        _at(context, spec.received_days_ago, 15) if spec.received_days_ago is not None else None
    )
    expected_arrival = (
        _day(context, -spec.dispatched_days_ago + transit)
        if spec.dispatched_days_ago is not None
        else None
    )
    plan.rows["transfer_proposals"].append(
        {
            "id": transfer_id,
            "proposal_code": spec.code,
            "donor_facility_id": plan.facility_ids[spec.donor],
            "recipient_facility_id": plan.facility_ids[spec.recipient],
            "medicine_id": plan.medicine_ids[spec.medicine],
            "route_id": seed_id("route", f"{spec.donor}>{spec.recipient}"),
            "status": status.value,
            "proposed_quantity": spec.quantity,
            "estimated_transport_days": transit,
            "proposed_arrival_date": _day(
                context,
                -spec.created_days_ago + DISPATCH_HANDLING_DAYS + transit,
            ),
            "expected_arrival_date": expected_arrival,
            "decision_summary": (
                f"Seeded demo history: transfer {spec.quantity} {spec.medicine} units "
                f"from {spec.donor} to {spec.recipient}."
            ),
            "evidence": {
                "seeded": True,
                "note": "Synthetic history record created by the demo seed; "
                "not produced by the redistribution engine.",
            },
            "notes": None,
            "status_reason": spec.status_reason,
            "algorithm_version": SEED_ALGORITHM_VERSION,
            "created_source": CreatedSource.SEED.value,
            "reviewed_by_label": DEMO_OPERATOR_LABEL if reviewed_at is not None else None,
            "reviewed_at": reviewed_at,
            "dispatched_at": dispatched_at,
            "received_at": received_at,
            "created_at": created_at,
            "updated_at": received_at or dispatched_at or reviewed_at or created_at,
        }
    )
    plan.rows["transfer_items"].append(
        {
            "id": seed_id("transfer_item", spec.code),
            "transfer_proposal_id": transfer_id,
            "inventory_batch_id": donor_row["id"],
            "quantity": spec.quantity,
            "expiry_date_at_proposal": donor_row["expires_on"],
        }
    )
    _audit(
        context,
        "TRANSFER_PROPOSED",
        "transfer_proposal",
        transfer_id,
        None,
        {"status": "proposed", "quantity": spec.quantity},
        None,
        created_at,
    )
    if status is TransferStatus.REJECTED:
        _audit(
            context,
            "TRANSFER_REJECTED",
            "transfer_proposal",
            transfer_id,
            {"status": "proposed"},
            {"status": "rejected"},
            spec.status_reason,
            reviewed_at,
        )
        return
    if reviewed_at is None:
        return
    _audit(
        context,
        "TRANSFER_APPROVED",
        "transfer_proposal",
        transfer_id,
        {"status": "proposed"},
        {"status": "approved"},
        None,
        reviewed_at,
    )
    reservation_id = seed_id("reservation", spec.code)
    active = status is TransferStatus.APPROVED
    plan.rows["stock_reservations"].append(
        {
            "id": reservation_id,
            "inventory_batch_id": donor_row["id"],
            "transfer_proposal_id": transfer_id,
            "quantity": spec.quantity,
            "status": (ReservationStatus.ACTIVE if active else ReservationStatus.CONSUMED).value,
            "created_at": reviewed_at,
            "released_at": None if active else dispatched_at,
        }
    )
    if active:
        donor_row["reserved_quantity"] += spec.quantity
    _audit(
        context,
        "RESERVATION_CREATED",
        "stock_reservation",
        reservation_id,
        None,
        {"status": "active", "quantity": spec.quantity},
        None,
        reviewed_at,
    )
    if dispatched_at is None or spec.dispatched_days_ago is None:
        return
    _movement(
        context,
        donor_row["id"],
        MovementType.TRANSFER_DISPATCH,
        -spec.quantity,
        _day(context, -spec.dispatched_days_ago),
        "transfer_proposal",
        transfer_id,
        SEED_ACTOR_LABEL,
        f"dispatch|{spec.code}",
        dispatched_at,
    )
    _audit(
        context,
        "TRANSFER_DISPATCHED_SIMULATED",
        "transfer_proposal",
        transfer_id,
        {"status": "approved"},
        {"status": "dispatched_simulated"},
        None,
        dispatched_at,
    )
    _audit(
        context,
        "RESERVATION_CONSUMED",
        "stock_reservation",
        reservation_id,
        {"status": "active"},
        {"status": "consumed"},
        None,
        dispatched_at,
    )
    if received_at is None or spec.received_days_ago is None:
        return
    received_key = batch_key(spec.recipient, spec.medicine, f"from:{spec.code}")
    received_row: dict[str, Any] = {
        **donor_row,
        "id": seed_id("batch", received_key),
        "facility_id": plan.facility_ids[spec.recipient],
        "on_hand_quantity": spec.quantity,
        "reserved_quantity": 0,
        "status": BatchStatus.AVAILABLE.value,
        "source_reference": spec.code,
    }
    plan.batch_rows[received_key] = received_row
    plan.rows["inventory_batches"].append(received_row)
    _movement(
        context,
        received_row["id"],
        MovementType.TRANSFER_RECEIPT,
        spec.quantity,
        _day(context, -spec.received_days_ago),
        "transfer_proposal",
        transfer_id,
        SEED_ACTOR_LABEL,
        f"receipt|{spec.code}",
        received_at,
    )
    _audit(
        context,
        "TRANSFER_RECEIVED_SIMULATED",
        "transfer_proposal",
        transfer_id,
        {"status": "dispatched_simulated"},
        {"status": "received_simulated"},
        None,
        received_at,
    )


def _movement(
    context: SeedContext,
    batch_id: uuid.UUID,
    movement_type: MovementType,
    delta: int,
    business_date: date,
    reference_type: str | None,
    reference_id: uuid.UUID | None,
    actor_label: str | None,
    key: str,
    created_at: datetime | None = None,
) -> None:
    context.plan.rows["inventory_movements"].append(
        {
            "id": seed_id("movement", key),
            "inventory_batch_id": batch_id,
            "movement_type": movement_type.value,
            "quantity_delta": delta,
            "reference_type": reference_type,
            "reference_id": reference_id,
            "actor_label": actor_label,
            "business_date": business_date,
            "created_at": created_at or datetime.combine(business_date, time(6), tzinfo=UTC),
        }
    )


def _audit(
    context: SeedContext,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | None,
    before: dict[str, Any] | None,
    after: dict[str, Any] | None,
    reason: str | None,
    created_at: datetime | None,
) -> None:
    index = len(context.plan.rows["audit_logs"])
    context.plan.rows["audit_logs"].append(
        {
            "id": seed_id("audit", f"{index}|{action}|{entity_id}"),
            "actor_type": ActorType.SEED.value,
            "actor_label": SEED_ACTOR_LABEL,
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "before_state": before,
            "after_state": after,
            "reason": reason,
            "created_at": created_at,
        }
    )
