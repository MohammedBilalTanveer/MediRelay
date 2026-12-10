"""E7 recommended inventory action per expiry row (hand-calculated expectations).

Setup as in test_expiry.py: as_of D = 2026-12-07, Policy() defaults (dispatch_handling_days 1,
receiving_buffer_days 7), demand 5/day for 90 observed days. A batch expiring at D+n is consumed
on n days, so 1000 units expiring at D+n leave 1000 - 5n units.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.algorithms.enums import (
    BatchStatus,
    CandidateStatus,
    ConsumptionDataStatus,
    ExpiryAssessmentStatus,
    ExpiryRecommendedAction,
    FacilityStatus,
    ReasonCode,
    RouteStatus,
    StorageRequirement,
)
from app.algorithms.expiry import assess_expiry, recommend_expiry_action
from app.algorithms.redistribution import (
    FacilityInfo,
    MedicineInfo,
    PairData,
    RecipientInput,
    RouteInfo,
    find_recipient_options,
)
from app.algorithms.types import BatchState, ConsumptionRecord, Policy

D = date(2026, 12, 7)
A = ExpiryRecommendedAction
S = ExpiryAssessmentStatus


def day(n: int) -> date:
    return D + timedelta(days=n)


def demand(rate: int = 5) -> tuple[ConsumptionRecord, ...]:
    return tuple(
        ConsumptionRecord(day(-o), rate, ConsumptionDataStatus.OBSERVED) for o in range(1, 91)
    )


def batch(units: int, exp: int | None, status: BatchStatus = BatchStatus.AVAILABLE) -> BatchState:
    return BatchState("A", "N-A", None if exp is None else day(exp), units, 0, status)


def action_for(
    b: BatchState,
    *,
    consumption: tuple[ConsumptionRecord, ...] | None = None,
    policy: Policy | None = None,
) -> tuple[ExpiryAssessmentStatus, ExpiryRecommendedAction]:
    result = assess_expiry(
        as_of=D,
        batches=[b],
        consumption=demand() if consumption is None else consumption,
        inbound=[],
        policy=policy or Policy(),
    )
    (only,) = result.batches
    return only.assessment_status, only.recommended_action


@pytest.mark.parametrize(
    ("b", "consumption", "expected"),
    [
        (batch(100, 40, BatchStatus.RECALLED), None, (S.BLOCKED, A.KEEP_SEGREGATED)),
        (batch(100, 40, BatchStatus.QUARANTINED), None, (S.BLOCKED, A.KEEP_SEGREGATED)),
        (batch(50, 0), None, (S.EXPIRED, A.WRITE_OFF)),
        (batch(50, -3), None, (S.EXPIRED, A.WRITE_OFF)),
        (batch(50, None), None, (S.EXPIRY_UNKNOWN, A.VERIFY_EXPIRY_DATE)),
        (batch(1000, 40), (), (S.DEMAND_UNKNOWN, A.REVIEW_DEMAND_DATA)),
        # 40 days x 5 = 200 consumed of 100: no residual, keep using in FEFO order.
        (batch(100, 40), None, (S.ASSESSED, A.CONTINUE_FEFO_USE)),
        # 40 days x 5 = 200 consumed of 1000: 800 residual, 40 > 1 + 7 days: movable.
        (batch(1000, 40), None, (S.ASSESSED, A.FIND_RECIPIENT)),
        # 5 days: 25 consumed, 975 residual, but 5 <= 8 days: no recipient can accept it (B4).
        (batch(1000, 5), None, (S.ASSESSED, A.PREPARE_WRITE_OFF)),
    ],
)
def test_action_follows_assessment(
    b: BatchState,
    consumption: tuple[ConsumptionRecord, ...] | None,
    expected: tuple[ExpiryAssessmentStatus, ExpiryRecommendedAction],
) -> None:
    assert action_for(b, consumption=consumption) == expected


@pytest.mark.parametrize(
    ("days", "expected"),
    [(1, A.PREPARE_WRITE_OFF), (8, A.PREPARE_WRITE_OFF), (9, A.FIND_RECIPIENT)],
)
def test_shortest_possible_move_boundary(days: int, expected: ExpiryRecommendedAction) -> None:
    # dispatch_handling_days 1 + receiving_buffer_days 7 = 8: a batch must expire after D+8.
    assert action_for(batch(1000, days)) == (S.ASSESSED, expected)


def test_boundary_follows_policy() -> None:
    policy = Policy(dispatch_handling_days=1, receiving_buffer_days=2)
    assert action_for(batch(1000, 3), policy=policy)[1] is A.PREPARE_WRITE_OFF
    assert action_for(batch(1000, 4), policy=policy)[1] is A.FIND_RECIPIENT


def test_pure_rule_without_projection() -> None:
    policy = Policy()
    assert recommend_expiry_action(S.ASSESSED, 0, 3, policy) is A.CONTINUE_FEFO_USE
    assert recommend_expiry_action(S.ASSESSED, None, 30, policy) is A.CONTINUE_FEFO_USE
    assert recommend_expiry_action(S.ASSESSED, 10, None, policy) is A.PREPARE_WRITE_OFF
    assert recommend_expiry_action(S.EXPIRED, 50, 0, policy) is A.WRITE_OFF


def _recipient_search(days_to_expiry: int) -> tuple[CandidateStatus, tuple[ReasonCode, ...]]:
    """R8 for a donor batch over a zero-day route to a recipient that is short of the medicine."""
    donor = FacilityInfo("donor", "DON", FacilityStatus.ACTIVE, True)
    recipient = FacilityInfo("rec", "REC", FacilityStatus.ACTIVE, True)
    result = find_recipient_options(
        as_of=D,
        donor=donor,
        donor_data=PairData(batches=(batch(1000, days_to_expiry),), consumption=demand()),
        batch_id="A",
        medicine=MedicineInfo("m", StorageRequirement.ROOM_TEMPERATURE),
        recipients=(
            RecipientInput(
                facility=recipient,
                route=RouteInfo("r", 0, True, RouteStatus.AVAILABLE),
                data=PairData(consumption=demand(40)),
            ),
        ),
        policy=Policy(),
    )
    (candidate,) = result.candidates
    return candidate.status, candidate.reason_codes


def test_prepare_write_off_matches_recipient_search() -> None:
    # The boundary is the recipient search's own (R8/B4): at 8 days even the fastest route
    # fails on shelf life; at 9 days the same route is feasible.
    status, reasons = _recipient_search(8)
    assert status is CandidateStatus.REJECTED
    assert ReasonCode.BATCH_EXPIRES_BEFORE_ARRIVAL in reasons
    assert _recipient_search(9)[0] is CandidateStatus.FEASIBLE
