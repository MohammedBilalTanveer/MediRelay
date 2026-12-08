"""Live-data and persisted-proposal validation for simulated transfers."""

from __future__ import annotations

import dataclasses
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.enums import BatchStatus, CandidateStatus, ReasonCode
from app.algorithms.redistribution import DonorInput, find_redistribution_options
from app.algorithms.types import Policy
from app.core.errors import BusinessValidationError, NotFoundError
from app.models import Facility, InventoryBatch, Medicine, TransferProposal, TransportRoute
from app.repositories.analytics_inputs import load_pair_inputs
from app.services.redistribution_mappers import (
    candidate_out,
    facility_info,
    medicine_info,
    pair_data,
    route_info,
)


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
    candidate: dict[str, Any] | None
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
    """Re-run redistribution eligibility against current data and the named batches.

    `released` adds back units already reserved by this very proposal (approved revalidation).
    """
    facilities = {
        facility.id: facility
        for facility in session.scalars(
            select(Facility).where(Facility.id.in_([donor_id, recipient_id]))
        )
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
    donor_pair = pair_data(inputs.get((donor_id, medicine_id)))
    if released:
        donor_pair = dataclasses.replace(
            donor_pair,
            batches=tuple(
                dataclasses.replace(
                    batch, reserved=max(0, batch.reserved - released[uuid.UUID(batch.batch_id)])
                )
                if uuid.UUID(batch.batch_id) in released
                else batch
                for batch in donor_pair.batches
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
        recipient=facility_info(recipient),
        recipient_data=pair_data(inputs.get((recipient_id, medicine_id))),
        medicine=medicine_info(medicine),
        donors=[DonorInput(facility_info(donor), route_info(route), donor_pair)],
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

    states = {batch.batch_id: batch for batch in donor_pair.batches}
    allocations = {batch.batch_id: batch for batch in candidate.batches} if candidate else {}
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
            allocation = allocations.get(str(batch_id))
            if feasible and allocation is None:
                fail(
                    "batch_allocation",
                    ReasonCode.INSUFFICIENT_TRANSFERABLE_QUANTITY,
                    f"Batch {label} is not part of the engine allocation for this donor.",
                )
            elif allocation is not None and quantity > allocation.absorbable_units:
                fail(
                    "item_absorbable",
                    ReasonCode.RECIPIENT_CANNOT_CONSUME_BEFORE_EXPIRY,
                    f"Batch {label}: recipient can absorb {allocation.absorbable_units} units "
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
        facility_map = {str(facility.id): facility for facility in facilities.values()}
        out = candidate_out(candidate, facility_map)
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


def validate_stored_transfer(
    session: Session,
    as_of: date,
    policy: Policy,
    proposal: TransferProposal,
    released: Mapping[uuid.UUID, int] | None = None,
) -> TransferValidation:
    value = proposal.evidence.get("horizon_days") if isinstance(proposal.evidence, dict) else None
    horizon = int(value) if isinstance(value, int) else policy.redistribution_horizon_days
    return validate_transfer(
        session,
        as_of,
        policy,
        donor_id=proposal.donor_facility_id,
        recipient_id=proposal.recipient_facility_id,
        medicine_id=proposal.medicine_id,
        horizon_days=horizon,
        items=[(item.inventory_batch_id, item.quantity) for item in proposal.items],
        released=released,
    )
