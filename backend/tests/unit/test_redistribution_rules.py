"""R1-R8 redistribution engine: donor, route and storage checks, safety, ranking and validation
(setup in `redistribution_support`).
"""

from __future__ import annotations

import pytest

from app.algorithms.enums import CandidateStatus, FacilityStatus, RouteStatus
from app.algorithms.redistribution import (
    DonorInput,
    PairData,
    RecipientInput,
    find_recipient_options,
)
from tests.unit.redistribution_support import (
    COLD,
    MED,
    POLICY,
    RECIPIENT,
    D,
    R,
    batch,
    demand,
    donor,
    fac,
    only,
    pair,
    route,
    run,
)

# --- donor facility / route / storage checks --------------------------------------------------


def test_closed_donor_route_and_storage_failures_list_every_code() -> None:
    closed = donor("CLO", [batch("a", 200, 200)], status=FacilityStatus.TEMPORARILY_CLOSED)
    no_route = donor("NOR", [batch("a", 200, 200)], transit=None)
    down = donor("DWN", [batch("a", 200, 200)], route_status=RouteStatus.UNAVAILABLE)
    result = run([closed, no_route, down])
    codes = {c.donor.code: c.reason_codes for c in result.candidates}
    assert codes["CLO"] == (R.DONOR_CLOSED_OR_INACTIVE,)
    assert codes["NOR"] == (R.NO_TRANSPORT_ROUTE,)
    assert codes["DWN"] == (R.TRANSPORT_ROUTE_UNAVAILABLE,)
    assert all(c.status is CandidateStatus.REJECTED for c in result.candidates)
    no_route_c = next(c for c in result.candidates if c.donor.code == "NOR")
    assert no_route_c.route is None and no_route_c.estimated_arrival_date is None


def test_cold_chain_needs_capable_route_and_recipient_storage() -> None:
    ok = donor("OK", [batch("a", 200, 200)])
    warm_route = donor("WRM", [batch("a", 200, 200)], cold_route=False)
    result = run([ok, warm_route], medicine=COLD)
    by = {c.donor.code: c for c in result.candidates}
    assert by["OK"].status is CandidateStatus.FEASIBLE
    assert by["WRM"].reason_codes == (R.STORAGE_REQUIREMENT_UNSUPPORTED,)
    no_cold = run([ok], medicine=COLD, recipient=fac("REC", cold=False))
    assert only(no_cold).reason_codes == (R.STORAGE_REQUIREMENT_UNSUPPORTED,)


def test_transport_beyond_horizon_is_rejected() -> None:
    c = only(run([donor("FAR", [batch("a", 200, 200)], transit=40)], horizon=30))
    assert R.TRANSPORT_EXCEEDS_SHORTAGE_WINDOW in c.reason_codes
    assert c.status is CandidateStatus.REJECTED


def test_protected_breach_when_donor_stock_is_below_protection() -> None:
    c = only(run([donor("DON", [batch("a", 17, 200)])]))  # protected 17 == usable -> surplus 0
    assert R.DONOR_PROTECTED_STOCK_BREACH in c.reason_codes
    assert c.donor_surplus == 0 and c.transfer_quantity == 0


def test_unknown_donor_lead_time_uses_policy_fallback_with_warning() -> None:
    no_lead = DonorInput(
        fac("DON"), route(1), PairData(batches=(batch("a", 200, 200),), consumption=demand(1))
    )
    c = only(run([no_lead]))
    assert c.donor_protected_quantity == 37  # 1 * (30 fallback + 7)
    assert R.LEAD_TIME_UNKNOWN in {w.code for w in c.warnings}


# --- donor post-transfer safety (R4.10) and expiry rescue -------------------------------------


def test_donor_safety_binary_search_reduces_quantity() -> None:
    # Donor rate 5, W = 17, protected 85. Batch a (100) expires D+9: usable, not transfer-eligible,
    # and 55 of it expire unused. Batch b = 85. Surplus 100 would allow taking all 85 of b, which
    # would leave unmet demand after a expires; only 45 may leave (b must still cover 8 days * 5).
    don = donor("DON", [batch("a", 100, 9), batch("b", 85, 300)], rate=5)
    c = only(run([don], recipient_rate=100))
    assert c.donor_surplus == 100
    assert c.transfer_quantity == 45
    assert c.status is CandidateStatus.FEASIBLE
    assert c.donor_usable_available_after == 185 - 45 >= c.donor_protected_quantity  # type: ignore[operator]


def test_units_rescued_from_expiry_counts_donor_residual_removed() -> None:
    # Donor rate 5, a = 100 expiring D+10 would strand 50 units (10 days * 5 consumed). Sending 100
    # of a rescues those 50. Recipient absorbs a on D+2 only (cutoff D+3) at 100/day.
    don = donor("DON", [batch("a", 100, 10), batch("b", 85, 300)], rate=5)
    c = only(run([don], recipient_rate=100))
    assert c.units_rescued_from_expiry == 50
    assert c.transfer_quantity == 100
    assert {b.batch_id: b.quantity for b in c.batches} == {"a": 100}


# --- ranking ----------------------------------------------------------------------------------


def test_ranking_is_r7_and_rejected_candidates_come_last() -> None:
    own = [batch("own", 100, 300)]  # recipient lasts until D+10 -> preventive when A <= D+10
    big = donor("BIG", [batch("a", 400, 200)], transit=1)
    small = donor("SML", [batch("a", 60, 200)], transit=1)
    tie = donor("AAA", [batch("a", 60, 200)], transit=1)
    late = donor("LAT", [batch("a", 2000, 200)], transit=12)  # A = D+14 > stockout D+10
    closed = donor("CLO", [batch("a", 400, 200)], status=FacilityStatus.INACTIVE)
    blocked = donor("BLK", [batch("a", 17, 200)])
    result = run([late, closed, small, big, blocked, tie], recipient_batches=own)
    order = [c.donor.code for c in result.candidates]
    assert order == ["BIG", "AAA", "SML", "LAT", "BLK", "CLO"]
    statuses = [c.status for c in result.candidates]
    assert statuses == [CandidateStatus.FEASIBLE] * 4 + [CandidateStatus.REJECTED] * 2
    preventive = [c.is_preventive for c in result.candidates[:4]]
    assert preventive == [True, True, True, False]
    assert all(c.reason_codes for c in result.candidates if c.status is CandidateStatus.REJECTED)


def test_recipient_is_never_its_own_donor() -> None:
    self_donor = DonorInput(RECIPIENT, route(1), pair([batch("a", 200, 200)], 1))
    assert run([self_donor]).candidates == ()


def test_horizon_bounds_are_validated() -> None:
    with pytest.raises(ValueError):
        run([], horizon=6)
    with pytest.raises(ValueError):
        run([], horizon=91)


# --- R8 recipient search for one batch --------------------------------------------------------


def test_recipient_options_are_restricted_to_the_single_batch() -> None:
    don = donor("DON", [batch("a", 400, 30), batch("b", 400, 300)], rate=1)
    needy = RecipientInput(fac("NEE"), route(1), pair([], 10))
    satisfied = RecipientInput(fac("SAT"), route(1), pair([batch("x", 5000, 300)], 10))
    cold_blind = RecipientInput(fac("CLD", cold=False), None, pair([], 10))
    unknown = RecipientInput(fac("UNK"), route(1), pair([], None))
    result = find_recipient_options(
        as_of=D,
        donor=don.facility,
        donor_data=don.data,
        batch_id="a",
        medicine=MED,
        recipients=[
            unknown,
            satisfied,
            cold_blind,
            needy,
            RecipientInput(don.facility, None, don.data),
        ],
        policy=POLICY,
    )
    by = {c.recipient.code: c for c in result.candidates}
    assert set(by) == {"NEE", "SAT", "CLD", "UNK"}  # the donor itself is skipped
    assert result.candidates[0].recipient.code == "NEE"
    # a expires D+30 -> cutoff D+23; recipient consumes D+2..D+22 = 21 days * 10 = 210 of a.
    assert by["NEE"].status is CandidateStatus.FEASIBLE
    assert by["NEE"].absorbable_units == 210
    assert by["NEE"].transfer_quantity == 210  # < surplus 783, < gap 280, batch 400, absorbable 210
    assert by["NEE"].recipient_gap == 300
    assert by["SAT"].reason_codes == (R.NO_RECIPIENT_GAP,)
    assert by["UNK"].reason_codes == (R.DATA_INSUFFICIENT,)
    assert by["CLD"].reason_codes == (R.NO_TRANSPORT_ROUTE,)
    assert [c.status for c in result.candidates] == [CandidateStatus.FEASIBLE] + [
        CandidateStatus.REJECTED
    ] * 3
