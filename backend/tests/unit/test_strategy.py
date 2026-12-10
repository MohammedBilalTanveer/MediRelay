"""ST1-ST3 strategy comparison (hand-built inputs).

Setup follows test_redistribution.py: D = 2026-12-07, Policy() defaults, donors with rate 1 and a
10 day lead time (protected 17, so surplus = units - 17), route of 1 transit day (arrival D + 2).
"""

from __future__ import annotations

from dataclasses import replace

from app.algorithms.enums import ReasonCode, StrategyCode
from app.algorithms.redistribution import DonorInput
from app.algorithms.strategy import StrategyPlan, StrategyResult, compare_strategies
from app.algorithms.types import BatchState
from tests.unit.redistribution_support import (
    MED,
    POLICY,
    RECIPIENT,
    D,
    batch,
    day,
    donor,
    pair,
)

A = StrategyCode.A_SINGLE_DONOR
B = StrategyCode.B_MULTI_DONOR
C = StrategyCode.C_TRANSFER_PLUS_PROCUREMENT
PD = StrategyCode.D_PROCUREMENT_ONLY


def compare(
    donors: list[DonorInput],
    *,
    rate: int | None = 10,
    stock: list[BatchState] | None = None,
    no_supplier: bool = False,
    horizon: int = 30,
) -> StrategyResult:
    data = pair(stock or [], rate)
    if no_supplier:
        data = replace(data, supplier_options=())
    return compare_strategies(
        as_of=D,
        recipient=RECIPIENT,
        recipient_data=data,
        medicine=MED,
        donors=donors,
        policy=POLICY,
        horizon_days=horizon,
    )


def plan(result: StrategyResult, code: StrategyCode) -> StrategyPlan:
    return next(p for p in result.plans if p.code == code)


def test_always_four_plans_in_order_with_labels_and_no_optimal_wording() -> None:
    result = compare([donor("D1", [batch("a", 200, 200)])])
    assert [p.code for p in result.plans] == [A, B, C, PD]
    assert [p.label for p in result.plans] == [
        "Single donor transfer",
        "Multi-donor transfer",
        "Transfers + procurement",
        "Procurement only",
    ]
    assert all("optimal" not in p.label.lower() for p in result.plans)
    assert result.algorithm_version.value == "strategy-baseline-1.0.0"


def test_single_donor_closes_gap_so_a_and_b_are_equal_and_a_is_recommended() -> None:
    # Recipient rate 1, nothing in stock: gap 30, arrival D+2 -> addressable 28. Donor 1 covers all
    # of it; donor 2 then has nothing left to address and is not used.
    result = compare(
        [donor("D1", [batch("a", 200, 200)]), donor("D2", [batch("b", 200, 200)])], rate=1
    )
    a, b = plan(result, A), plan(result, B)
    assert a.feasible and b.feasible
    assert a.total_transfer_units == b.total_transfer_units == 28
    assert a.donors_used == b.donors_used == 1
    assert a.projected_unmet_units_after == b.projected_unmet_units_after == 2  # days 0 and 1
    assert [t.donor.code for t in a.transfers] == [t.donor.code for t in b.transfers]
    assert result.recipient.recipient_gap == 30
    assert result.recommended_plan_code == A  # ties on unmet/procurement/donors/arrival -> code


def test_two_donors_needed_so_multi_donor_beats_single() -> None:
    # Recipient rate 10, nothing in stock: gap 300. Each donor holds 50 -> surplus 33.
    result = compare([donor("D1", [batch("a", 50, 200)]), donor("D2", [batch("b", 50, 200)])])
    a, b, c, d = (plan(result, code) for code in (A, B, C, PD))
    assert a.total_transfer_units == 33 and a.donors_used == 1
    assert b.total_transfer_units == 66 and b.donors_used == 2
    assert b.projected_unmet_units_after < a.projected_unmet_units_after
    assert a.projected_unmet_units_after == 300 - 33
    assert b.projected_unmet_units_after == 300 - 66
    # C: B's transfers count as inbound, so the order only covers the remainder of the target.
    assert c.procurement is not None and d.procurement is not None
    assert c.procurement.raw_quantity == d.procurement.raw_quantity - 66
    assert c.procurement.estimated_arrival_date == day(10)
    assert c.projected_unmet_units_after < b.projected_unmet_units_after
    assert result.recommended_plan_code == C  # lowest projected unmet units


def test_multi_donor_totals_never_exceed_any_donor_surplus_or_batch() -> None:
    donors = [
        donor("D1", [batch("a", 50, 200)]),  # surplus 33
        donor("D2", [batch("b", 80, 200)]),  # surplus 63
        donor("D3", [batch("c", 30, 100), batch("d", 30, 200)]),  # surplus 43
    ]
    surplus = {"D1": 33, "D2": 63, "D3": 43}
    available = {"a": 50, "b": 80, "c": 30, "d": 30}
    b = plan(compare(donors), B)
    assert b.donors_used == 3
    for t in b.transfers:
        assert t.quantity <= surplus[t.donor.code]
        assert t.quantity == sum(x.quantity for x in t.batches)
        for x in t.batches:
            assert 0 < x.quantity <= available[x.batch_id]
    assert len({t.donor.code for t in b.transfers}) == len(b.transfers)  # each donor once


def test_no_donors_leaves_transfer_plans_infeasible_and_procurement_recommended() -> None:
    result = compare([])
    a, b, c, d = (plan(result, code) for code in (A, B, C, PD))
    for p in (a, b, c):
        assert not p.feasible
        assert p.transfers == () and p.total_transfer_units == 0 and p.donors_used == 0
        assert p.reason_codes == (ReasonCode.INSUFFICIENT_TRANSFERABLE_QUANTITY,)
        assert p.projected_unmet_units_after == 300  # unchanged baseline gap
    assert d.feasible and d.procurement is not None
    assert result.recommended_plan_code == PD
    assert len(result.plans) == 4


def test_rejected_donors_reasons_are_reported_on_infeasible_plans() -> None:
    result = compare([donor("D1", [batch("a", 10, 200)])])  # 10 < protected 17 -> breach
    a = plan(result, A)
    assert not a.feasible
    assert ReasonCode.DONOR_PROTECTED_STOCK_BREACH in a.reason_codes
    assert result.recommended_plan_code == PD


def test_unknown_lead_time_gives_no_procurement_arrival_and_is_not_counted() -> None:
    result = compare([], no_supplier=True)
    d = plan(result, PD)
    assert d.feasible and d.procurement is not None
    assert d.procurement.estimated_arrival_date is None
    assert d.procurement.supplier is None
    assert d.procurement.suggested_quantity == d.procurement.raw_quantity > 0
    assert d.projected_unmet_units_after == 300  # no arrival date -> cannot offset unmet units
    assert any(w.code is ReasonCode.LEAD_TIME_UNKNOWN for w in result.warnings)


def test_non_preventive_plan_is_flagged() -> None:
    # Stockout already on D, transfer arrives D+2: it reduces the shortage but cannot prevent it.
    result = compare([donor("D1", [batch("a", 200, 200)])], rate=1)
    a = plan(result, A)
    assert not a.is_preventive
    assert ReasonCode.TRANSPORT_EXCEEDS_SHORTAGE_WINDOW in a.reason_codes
    assert not plan(result, PD).is_preventive  # supply arrives D+10 after the D stockout


def test_preventive_plan_closes_the_whole_gap_before_stockout() -> None:
    # 5 units at rate 1: stockout D+5, gap 25; the transfer arrives D+2 and covers all of it.
    result = compare([donor("D1", [batch("a", 200, 200)])], rate=1, stock=[batch("own", 5, 200)])
    a = plan(result, A)
    assert a.total_transfer_units == 25
    assert a.projected_unmet_units_after == 0
    assert a.is_preventive
    assert a.reason_codes == ()
    assert result.recommended_plan_code == A


def test_no_recipient_gap_makes_transfer_plans_infeasible() -> None:
    result = compare([donor("D1", [batch("a", 200, 200)])], rate=1, stock=[batch("own", 500, 300)])
    assert result.recipient.recipient_gap == 0
    for code in (A, B, C):
        p = plan(result, code)
        assert not p.feasible
        assert ReasonCode.NO_RECIPIENT_GAP in p.reason_codes
    d = plan(result, PD)
    assert d.projected_unmet_units_after == 0 and d.is_preventive


def test_unknown_recipient_demand_makes_every_plan_infeasible() -> None:
    result = compare([donor("D1", [batch("a", 200, 200)])], rate=None)
    assert [p.feasible for p in result.plans] == [False, False, False, False]
    assert result.recommended_plan_code is None
    assert ReasonCode.DATA_INSUFFICIENT in result.reason_codes
    d = plan(result, PD)
    assert d.procurement is None
