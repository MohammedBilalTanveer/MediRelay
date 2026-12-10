"""E1-E6 batch-aware expiry intelligence (fefo-projection-1.0.0).

Pure: no DB, IO, clock or randomness. FEFO consumption is delegated to the single projection
engine (`project_inventory`, section 6); this module only lists batches (E1), classifies them
(E2/E3) and grades the projected residual (E4/E6).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal

from app.algorithms.demand import compute_demand_baseline
from app.algorithms.enums import (
    BatchStatus,
    ExpiryAssessmentStatus,
    ExpiryRecommendedAction,
    ExpiryRiskLevel,
    ReasonCode,
)
from app.algorithms.inventory import (
    classify_inbound,
    inbound_arrivals,
    is_expired,
    usable_lots,
)
from app.algorithms.projection import project_inventory
from app.algorithms.types import (
    BatchExpiryAssessment,
    BatchState,
    ConsumptionRecord,
    DemandBaseline,
    DomainWarning,
    ExpiryAssessment,
    InboundEvent,
    LotOutcome,
    Policy,
    ProjectionResult,
)

_UNIT_TOLERANCE = Decimal("1E-9")


def _floor_units(value: Decimal) -> int:
    """C3 floor, ignoring sub-1e-9 Decimal rounding dust (9.999...9 is 10, 1e-27 is 0)."""
    return math.floor(value.quantize(_UNIT_TOLERANCE))


ALLOWED_WINDOWS: tuple[int, ...] = (7, 30, 60, 90)

_BLOCKED_REASON: dict[BatchStatus, ReasonCode] = {
    BatchStatus.RECALLED: ReasonCode.BATCH_RECALLED,
    BatchStatus.QUARANTINED: ReasonCode.BATCH_QUARANTINED,
    BatchStatus.DAMAGED: ReasonCode.BATCH_DAMAGED,
    BatchStatus.BLOCKED: ReasonCode.BATCH_BLOCKED,
}


def _is_listed(batch: BatchState, as_of: date, window: int) -> bool:
    """E1: on hand > 0 and (blocked, or expiry unknown, or expiring within the window)."""
    if batch.on_hand <= 0:
        return False
    if batch.status is not BatchStatus.AVAILABLE or batch.expires_on is None:
        return True
    return batch.expires_on <= as_of + timedelta(days=window)


_STATUS_ACTION: dict[ExpiryAssessmentStatus, ExpiryRecommendedAction] = {
    ExpiryAssessmentStatus.BLOCKED: ExpiryRecommendedAction.KEEP_SEGREGATED,
    ExpiryAssessmentStatus.EXPIRED: ExpiryRecommendedAction.WRITE_OFF,
    ExpiryAssessmentStatus.EXPIRY_UNKNOWN: ExpiryRecommendedAction.VERIFY_EXPIRY_DATE,
    ExpiryAssessmentStatus.DEMAND_UNKNOWN: ExpiryRecommendedAction.REVIEW_DEMAND_DATA,
}


def recommend_expiry_action(
    status: ExpiryAssessmentStatus,
    residual: int | None,
    days_to_expiry: int | None,
    policy: Policy,
) -> ExpiryRecommendedAction:
    """E7: one recommended inventory action per listed batch, from its E3/E4 assessment.

    An assessed batch with a projected residual can move only if it would still be usable on
    arrival (B4): even over a zero-day route it arrives after `dispatch_handling_days` and must
    not expire within `receiving_buffer_days` of arriving. A batch closer to expiry than that
    cannot be accepted anywhere, so the residual is prepared for write-off while local FEFO use
    continues; otherwise a recipient is searched for (R8).
    """
    if status is not ExpiryAssessmentStatus.ASSESSED:
        return _STATUS_ACTION[status]
    if not residual:
        return ExpiryRecommendedAction.CONTINUE_FEFO_USE
    shortest_move = policy.dispatch_handling_days + policy.receiving_buffer_days
    if days_to_expiry is None or days_to_expiry <= shortest_move:
        return ExpiryRecommendedAction.PREPARE_WRITE_OFF
    return ExpiryRecommendedAction.FIND_RECIPIENT


def _assess_batch(
    batch: BatchState,
    as_of: date,
    policy: Policy,
    adc_defined: bool,
    outcomes: dict[str, LotOutcome],
) -> BatchExpiryAssessment:
    """E2/E3/E4 for one listed batch; first matching rule wins."""
    days_to_expiry = (batch.expires_on - as_of).days if batch.expires_on is not None else None

    def build(
        status: ExpiryAssessmentStatus,
        reason: ReasonCode,
        *,
        consumed: int | None = None,
        residual: int | None = None,
        risk: ExpiryRiskLevel | None = None,
        write_off: bool = False,
    ) -> BatchExpiryAssessment:
        return BatchExpiryAssessment(
            batch_id=batch.batch_id,
            batch_number=batch.batch_number,
            status=batch.status,
            expires_on=batch.expires_on,
            days_to_expiry=days_to_expiry,
            on_hand=batch.on_hand,
            reserved=batch.reserved,
            available=batch.available,
            projected_consumed_before_expiry=consumed,
            projected_residual_at_expiry=residual,
            assessment_status=status,
            risk_level=risk,
            is_write_off_candidate=write_off,
            recommended_action=recommend_expiry_action(status, residual, days_to_expiry, policy),
            reason_codes=(reason,),
        )

    if batch.status is not BatchStatus.AVAILABLE:
        return build(ExpiryAssessmentStatus.BLOCKED, _BLOCKED_REASON[batch.status])
    if batch.expires_on is None or days_to_expiry is None:
        return build(ExpiryAssessmentStatus.EXPIRY_UNKNOWN, ReasonCode.EXPIRY_DATE_MISSING)
    if is_expired(batch.expires_on, as_of):
        return build(
            ExpiryAssessmentStatus.EXPIRED,
            ReasonCode.BATCH_EXPIRED,
            consumed=0,
            residual=batch.on_hand,
            write_off=True,
        )
    if not adc_defined:
        return build(ExpiryAssessmentStatus.DEMAND_UNKNOWN, ReasonCode.INSUFFICIENT_DEMAND_HISTORY)

    outcome = outcomes.get(batch.batch_id)
    consumed = _floor_units(outcome.consumed) if outcome is not None else 0
    residual = _floor_units(outcome.expired_residual) if outcome is not None else 0
    if residual > 0 and days_to_expiry <= policy.expiry_high_risk_days:
        risk = ExpiryRiskLevel.HIGH
    elif residual > 0:
        risk = ExpiryRiskLevel.MEDIUM
    else:
        risk = ExpiryRiskLevel.LOW
    reason = (
        ReasonCode.PROJECTED_RESIDUAL_AT_EXPIRY
        if residual > 0
        else ReasonCode.NO_PROJECTED_RESIDUAL
    )
    return build(
        ExpiryAssessmentStatus.ASSESSED, reason, consumed=consumed, residual=residual, risk=risk
    )


def assess_expiry(
    *,
    as_of: date,
    batches: Sequence[BatchState],
    consumption: Sequence[ConsumptionRecord],
    inbound: Sequence[InboundEvent],
    policy: Policy,
    window_days: int | None = None,
) -> ExpiryAssessment:
    """E1-E6: FEFO-projected residual at expiry per listed batch.

    The projection runs `window + 1` days (E1) over usable available units only (E5) with
    counted inbound (Q9) and the adjusted ADC (F5); undefined ADC means no projection (P3).
    Risk grades the projected residual, never proximity to expiry alone (E6).
    """
    window = window_days if window_days is not None else policy.expiry_window_days
    if window not in ALLOWED_WINDOWS:
        raise ValueError(f"window_days must be one of {ALLOWED_WINDOWS}")

    demand = compute_demand_baseline(consumption, as_of, policy)
    return assess_expiry_from_demand(
        as_of=as_of,
        batches=batches,
        inbound=inbound,
        policy=policy,
        demand=demand,
        window_days=window_days,
    )


def assess_expiry_from_demand(
    *,
    as_of: date,
    batches: Sequence[BatchState],
    inbound: Sequence[InboundEvent],
    policy: Policy,
    demand: DemandBaseline,
    window_days: int | None = None,
) -> ExpiryAssessment:
    """Assess expiry using a validated, already-computed demand baseline."""
    window = window_days if window_days is not None else policy.expiry_window_days
    if window not in ALLOWED_WINDOWS:
        raise ValueError(f"window_days must be one of {ALLOWED_WINDOWS}")

    classified = classify_inbound(inbound, as_of)
    adc: Decimal | None = demand.adjusted_adc

    projection: ProjectionResult | None = None
    if adc is not None:
        projection = project_inventory(
            as_of=as_of,
            horizon_days=window + 1,
            lots=usable_lots(batches, as_of),
            arrivals=inbound_arrivals(classified),
            daily_demand=adc,
        )
    outcomes = {lot.lot_key: lot for lot in projection.lots} if projection is not None else {}

    listed = sorted(
        (b for b in batches if _is_listed(b, as_of, window)),
        key=lambda b: (b.expires_on is None, b.expires_on or date.min, b.batch_number),
    )
    assessments = tuple(_assess_batch(b, as_of, policy, adc is not None, outcomes) for b in listed)

    total: int | None = None
    if adc is not None:
        total = sum(
            a.projected_residual_at_expiry or 0
            for a in assessments
            if a.assessment_status is ExpiryAssessmentStatus.ASSESSED
        )

    warnings: dict[ReasonCode, DomainWarning] = {w.code: w for w in demand.warnings}
    if any(ReasonCode.INBOUND_OVERDUE in c.reason_codes for c in classified):
        warnings.setdefault(
            ReasonCode.INBOUND_OVERDUE,
            DomainWarning(
                ReasonCode.INBOUND_OVERDUE,
                "Confirmed inbound past its expected arrival date was not counted (Q12).",
            ),
        )
    return ExpiryAssessment(
        as_of=as_of,
        window_days=window,
        demand=demand,
        projection=projection,
        batches=assessments,
        total_projected_residual=total,
        reason_codes=tuple(dict.fromkeys(demand.reason_codes)),
        warnings=tuple(warnings.values()),
    )
