"""Batch expiry risk across pairs (E1-E6): repository inputs -> pure `assess_expiry`."""

from __future__ import annotations

import uuid
from collections.abc import Collection
from datetime import date

from sqlalchemy.orm import Session

from app.algorithms.enums import ExpiryAssessmentStatus, ExpiryRiskLevel
from app.algorithms.expiry import assess_expiry
from app.algorithms.types import DomainWarning, Policy
from app.repositories.analytics_inputs import PairInputs, PairKey, load_pair_inputs
from app.schemas.dashboard import ExpiryRiskRow
from app.schemas.refs import FacilityRef, MedicineRef
from app.services.stockout import dp2_opt

_RISK_RANK = {ExpiryRiskLevel.HIGH: 0, ExpiryRiskLevel.MEDIUM: 1, ExpiryRiskLevel.LOW: 3}
_STATUS_RANK = {
    ExpiryAssessmentStatus.EXPIRED: 2,  # write-off candidates sit between medium and low
    ExpiryAssessmentStatus.DEMAND_UNKNOWN: 4,
    ExpiryAssessmentStatus.EXPIRY_UNKNOWN: 5,
    ExpiryAssessmentStatus.BLOCKED: 6,
}


def expiry_sort_key(row: ExpiryRiskRow) -> tuple[int, int, date, str]:
    """Residual risk first (high, medium, expired, low, unknown, blocked), then larger residual,
    then sooner expiry."""
    rank = (
        _RISK_RANK[row.risk_level]
        if row.risk_level is not None
        else _STATUS_RANK.get(row.assessment_status, 7)
    )
    return (rank, -(row.projected_residual_at_expiry or 0), row.expires_on, row.batch_number)


def expiry_rows(
    session: Session,
    as_of: date,
    policy: Policy,
    facilities: dict[uuid.UUID, FacilityRef],
    medicines: dict[uuid.UUID, MedicineRef],
    *,
    facility_ids: Collection[uuid.UUID] | None = None,
    medicine_ids: Collection[uuid.UUID] | None = None,
    window_days: int | None = None,
) -> tuple[list[ExpiryRiskRow], list[DomainWarning]]:
    inputs = load_pair_inputs(session, as_of, facility_ids=facility_ids, medicine_ids=medicine_ids)
    return expiry_rows_from_inputs(
        inputs,
        as_of,
        policy,
        facilities,
        medicines,
        window_days=window_days,
    )


def expiry_rows_from_inputs(
    inputs: dict[PairKey, PairInputs],
    as_of: date,
    policy: Policy,
    facilities: dict[uuid.UUID, FacilityRef],
    medicines: dict[uuid.UUID, MedicineRef],
    *,
    window_days: int | None = None,
) -> tuple[list[ExpiryRiskRow], list[DomainWarning]]:
    """Map expiry results for an already-loaded request-scoped pair mapping."""
    rows: list[ExpiryRiskRow] = []
    warnings: list[DomainWarning] = []
    for (facility_id, medicine_id), pair in inputs.items():
        result = assess_expiry(
            as_of=as_of,
            batches=pair.batches,
            consumption=pair.consumption,
            inbound=pair.inbound,
            policy=policy,
            window_days=window_days,
        )
        warnings.extend(result.warnings)
        adc = dp2_opt(result.demand.adjusted_adc)
        for b in result.batches:
            if b.expires_on is None or b.days_to_expiry is None:
                continue  # DB enforces expires_on; kept for type safety
            rows.append(
                ExpiryRiskRow(
                    batch_id=uuid.UUID(b.batch_id),
                    batch_number=b.batch_number,
                    facility=facilities[facility_id],
                    medicine=medicines[medicine_id],
                    expires_on=b.expires_on,
                    days_to_expiry=b.days_to_expiry,
                    on_hand_quantity=b.on_hand,
                    reserved_quantity=b.reserved,
                    available_quantity=b.available,
                    adjusted_adc=adc,
                    projected_consumed_before_expiry=b.projected_consumed_before_expiry,
                    projected_residual_at_expiry=b.projected_residual_at_expiry,
                    assessment_status=b.assessment_status,
                    risk_level=b.risk_level,
                    recommended_action=b.recommended_action,
                    data_quality_status=result.demand.data_quality_status,
                    reason_codes=[str(c) for c in b.reason_codes],
                )
            )
    rows.sort(key=expiry_sort_key)
    return rows, warnings
