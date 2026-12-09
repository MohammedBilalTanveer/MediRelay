"""Public redistribution donor and recipient option entry points."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from app.algorithms.enums import CandidateStatus
from app.algorithms.redistribution_candidate import candidate_rank_key, evaluate_candidate
from app.algorithms.redistribution_recipient import (
    analyse_recipient,
    check_horizon,
    recipient_summary,
)
from app.algorithms.redistribution_types import (
    DonorCandidate,
    DonorInput,
    FacilityInfo,
    MedicineInfo,
    PairData,
    RecipientCandidate,
    RecipientInput,
    RecipientOptionsResult,
    RedistributionResult,
)
from app.algorithms.types import DomainWarning, Policy

MIN_HORIZON_DAYS = 7
MAX_HORIZON_DAYS = 90


def find_redistribution_options(
    *,
    as_of: date,
    recipient: FacilityInfo,
    recipient_data: PairData,
    medicine: MedicineInfo,
    donors: Sequence[DonorInput],
    policy: Policy,
    horizon_days: int | None = None,
) -> RedistributionResult:
    horizon = horizon_days if horizon_days is not None else policy.redistribution_horizon_days
    check_horizon(horizon)
    context = analyse_recipient(
        as_of,
        recipient,
        medicine,
        recipient_data,
        horizon,
        policy,
    )
    reasons = [*context.demand.reason_codes, *context.blockers]
    candidates: tuple[DonorCandidate, ...] = ()
    if not context.blockers:
        evaluated = [
            evaluate_candidate(context, donor)
            for donor in donors
            if donor.facility.facility_id != recipient.facility_id
        ]
        candidates = tuple(sorted(evaluated, key=candidate_rank_key))
    return RedistributionResult(
        as_of=as_of,
        recipient=recipient_summary(context),
        candidates=candidates,
        reason_codes=tuple(dict.fromkeys(reasons)),
        warnings=context.warnings,
    )


def find_recipient_options(
    *,
    as_of: date,
    donor: FacilityInfo,
    donor_data: PairData,
    batch_id: str,
    medicine: MedicineInfo,
    recipients: Sequence[RecipientInput],
    policy: Policy,
    horizon_days: int | None = None,
) -> RecipientOptionsResult:
    horizon = horizon_days if horizon_days is not None else policy.redistribution_horizon_days
    check_horizon(horizon)
    rows: list[RecipientCandidate] = []
    warnings: list[DomainWarning] = []
    for candidate in recipients:
        if candidate.facility.facility_id == donor.facility_id:
            continue
        context = analyse_recipient(
            as_of,
            candidate.facility,
            medicine,
            candidate.data,
            horizon,
            policy,
        )
        warnings.extend(context.warnings)
        if context.blockers:
            rows.append(
                RecipientCandidate(
                    recipient=candidate.facility,
                    status=CandidateStatus.REJECTED,
                    is_preventive=False,
                    transfer_quantity=0,
                    estimated_arrival_date=None,
                    absorbable_units=0,
                    recipient_gap=context.gap,
                    reason_codes=context.blockers,
                    warnings=(),
                )
            )
            continue
        result = evaluate_candidate(
            context,
            DonorInput(donor, candidate.route, donor_data),
            only_batch_id=batch_id,
        )
        rows.append(
            RecipientCandidate(
                recipient=candidate.facility,
                status=result.status,
                is_preventive=result.is_preventive,
                transfer_quantity=result.transfer_quantity,
                estimated_arrival_date=result.estimated_arrival_date,
                absorbable_units=sum(batch.absorbable_units for batch in result.batches),
                recipient_gap=context.gap,
                reason_codes=result.reason_codes,
                warnings=result.warnings,
            )
        )

    def recipient_rank(row: RecipientCandidate) -> tuple[int, int, int, date, str]:
        if row.status is CandidateStatus.FEASIBLE:
            return (
                0,
                0 if row.is_preventive else 1,
                -row.transfer_quantity,
                row.estimated_arrival_date or date.max,
                row.recipient.code,
            )
        return (1, 0, 0, date.max, row.recipient.code)

    unique_warnings = {warning.code: warning for warning in warnings}
    return RecipientOptionsResult(
        as_of=as_of,
        batch_id=batch_id,
        candidates=tuple(sorted(rows, key=recipient_rank)),
        warnings=tuple(unique_warnings.values()),
    )
