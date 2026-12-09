"""Live-data and persisted-proposal validation for simulated transfers (DOMAIN_RULES T2/T3).

This module loads the current donor/recipient state, re-runs the redistribution engine for the
named donor and applies the pure item checks from `app.algorithms.transfer_checks`.
"""

from __future__ import annotations

import dataclasses
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.enums import CandidateStatus, ReasonCode
from app.algorithms.redistribution import (
    DonorCandidate,
    DonorInput,
    PairData,
    RedistributionResult,
    find_redistribution_options,
)
from app.algorithms.transfer_checks import (
    FailedCheck,
    check_transfer_items,
    check_transfer_total,
)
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

__all__ = ["FailedCheck", "TransferValidation", "validate_stored_transfer", "validate_transfer"]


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


def _with_released(donor_pair: PairData, released: Mapping[uuid.UUID, int] | None) -> PairData:
    """Add back units already reserved by this proposal (approved-state revalidation)."""
    if not released:
        return donor_pair
    return dataclasses.replace(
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


def _candidate_checks(
    result: RedistributionResult, candidate: DonorCandidate | None
) -> list[FailedCheck]:
    """Recipient-level blockers, or why the engine rejected this donor."""
    if candidate is None:
        return [
            FailedCheck(
                "recipient_gap", code, "The recipient has no addressable shortage or no data."
            )
            for code in result.reason_codes
        ]
    if candidate.status is CandidateStatus.REJECTED:
        return [
            FailedCheck("donor_candidate", code, "The donor is not feasible for this transfer.")
            for code in candidate.reason_codes
        ]
    return []


def _unknown_batch_check(
    session: Session, medicine_id: uuid.UUID
) -> Callable[[uuid.UUID], FailedCheck]:
    def describe(batch_id: uuid.UUID) -> FailedCheck:
        row = session.get(InventoryBatch, batch_id)
        if row is None:
            return FailedCheck(
                "batch_exists", ReasonCode.NO_ELIGIBLE_BATCH, f"Batch {batch_id} not found."
            )
        if row.medicine_id != medicine_id:
            return FailedCheck(
                "medicine_match",
                ReasonCode.MEDICINE_PRESENTATION_MISMATCH,
                f"Batch {row.batch_number} belongs to a different medicine record (M3).",
            )
        return FailedCheck(
            "batch_belongs_to_donor",
            ReasonCode.NO_ELIGIBLE_BATCH,
            f"Batch {row.batch_number} is not held by the donor.",
        )

    return describe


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
    donor_pair = _with_released(pair_data(inputs.get((donor_id, medicine_id))), released)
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
    candidate = result.candidates[0] if result.candidates else None

    failed = _candidate_checks(result, candidate)
    item_failures, total = check_transfer_items(
        items,
        donor_batches={batch.batch_id: batch for batch in donor_pair.batches},
        candidate=candidate,
        as_of=as_of,
        receiving_buffer_days=policy.receiving_buffer_days,
        unknown_batch=_unknown_batch_check(session, medicine_id),
    )
    failed.extend(item_failures)
    if candidate is not None and candidate.status is CandidateStatus.FEASIBLE:
        total_failure = check_transfer_total(total, candidate)
        if total_failure is not None:
            failed.append(total_failure)

    if candidate is None:
        return TransferValidation(tuple(failed), None, None, None, None, "")
    facility_map = {str(facility.id): facility for facility in facilities.values()}
    summary = (
        f"Transfer {total} {medicine.base_unit} of {medicine.name} from {donor.name} to "
        f"{recipient.name}; estimated arrival {candidate.estimated_arrival_date}. Donor "
        f"retains {candidate.donor_usable_available_before - total} usable available units "
        f"against a protected quantity of {candidate.donor_protected_quantity}; recipient "
        f"gap over the horizon is {result.recipient.recipient_gap} units."
    )
    return TransferValidation(
        failed=tuple(failed),
        candidate=candidate_out(candidate, facility_map).model_dump(mode="json"),
        route_id=uuid.UUID(candidate.route.route_id) if candidate.route else None,
        transport_days=candidate.estimated_transport_days,
        arrival_date=candidate.estimated_arrival_date,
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
