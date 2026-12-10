"""Property-based tests (Hypothesis) for invariants of the pure domain and security helpers.

Example-based tests pin documented scenarios; these generate many inputs to check rules that must
hold for every input: unit conservation in the FEFO projection (P1-P4), the quantity breakdown and
usable-lot rules (Q1-Q5, B1-B5), transfer truncation, the sliding-window rate limit and the
client-address resolver (D-076).
"""

from __future__ import annotations

import ipaddress
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from hypothesis import given, settings
from hypothesis import strategies as st

from app.algorithms.enums import BatchStatus
from app.algorithms.inventory import is_usable, quantity_breakdown, usable_lots
from app.algorithms.projection import project_inventory
from app.algorithms.redistribution_allocation import Allocation, truncate
from app.algorithms.transfer_checks import unusable_batch_check
from app.algorithms.types import Arrival, BatchState, Lot
from app.api.client_identity import resolve_client_ip
from app.api.rate_limit import SlidingWindowRateLimiter

AS_OF = date(2026, 12, 7)
TOLERANCE = Decimal("1E-9")

expiries = st.one_of(
    st.none(),
    st.integers(min_value=-10, max_value=90).map(lambda offset: AS_OF + timedelta(days=offset)),
)
statuses = st.sampled_from(list(BatchStatus))


@st.composite
def batches(draw: st.DrawFn) -> list[BatchState]:
    count = draw(st.integers(min_value=0, max_value=8))
    result = []
    for index in range(count):
        on_hand = draw(st.integers(min_value=0, max_value=500))
        result.append(
            BatchState(
                batch_id=f"b{index}",
                batch_number=f"LOT-{index}",
                expires_on=draw(expiries),
                on_hand=on_hand,
                reserved=draw(st.integers(min_value=0, max_value=on_hand)),
                status=draw(statuses),
            )
        )
    return result


@st.composite
def projection_inputs(draw: st.DrawFn) -> tuple[int, list[Lot], list[Arrival], Decimal]:
    horizon = draw(st.integers(min_value=1, max_value=60))
    lots = [
        Lot(f"lot{index}", draw(st.integers(0, 400)), draw(expiries))
        for index in range(draw(st.integers(0, 6)))
    ]
    arrivals = [
        Arrival(
            AS_OF + timedelta(days=draw(st.integers(0, 70))),
            Lot(f"arrival{index}", draw(st.integers(0, 400)), draw(expiries)),
        )
        for index in range(draw(st.integers(0, 4)))
    ]
    numerator = draw(st.integers(min_value=0, max_value=120))
    denominator = draw(st.sampled_from([1, 2, 3, 7]))
    return horizon, lots, arrivals, Decimal(numerator) / Decimal(denominator)


@settings(max_examples=300, deadline=None)
@given(projection_inputs())
def test_projection_conserves_units_and_meets_demand_exactly_once(
    data: tuple[int, list[Lot], list[Arrival], Decimal],
) -> None:
    horizon, lots, arrivals, demand = data
    result = project_inventory(
        as_of=AS_OF, horizon_days=horizon, lots=lots, arrivals=arrivals, daily_demand=demand
    )

    assert len(result.days) == horizon
    for day in result.days:
        for value in (day.opening_available, day.consumed, day.unmet, day.closing_available):
            assert value >= -TOLERANCE
        # Every unit of daily demand is either consumed or reported unmet, never both or neither.
        assert abs(day.consumed + day.unmet - demand) <= TOLERANCE
    for outcome in result.lots:
        accounted = outcome.consumed + outcome.expired_residual + outcome.remaining_at_horizon_end
        assert abs(accounted - outcome.initial_units) <= TOLERANCE
        if outcome.expires_on is not None and outcome.expired_on is not None:
            assert outcome.expired_on >= outcome.expires_on
    total_consumed = sum((day.consumed for day in result.days), Decimal(0))
    assert abs(total_consumed + result.total_unmet - demand * horizon) <= TOLERANCE * horizon
    if result.total_unmet > TOLERANCE:
        assert result.stockout_date is not None


@given(batches())
def test_quantity_breakdown_partitions_on_hand_and_subtracts_reservations_once(
    states: list[BatchState],
) -> None:
    breakdown = quantity_breakdown(states, AS_OF)
    unknown_expiry_available = sum(
        state.on_hand
        for state in states
        if state.status is BatchStatus.AVAILABLE and state.expires_on is None
    )
    assert (
        breakdown.usable_quantity
        + breakdown.blocked_quantity
        + breakdown.expired_quantity
        + unknown_expiry_available
        == breakdown.on_hand_total
    )
    assert 0 <= breakdown.reserved_quantity <= breakdown.usable_quantity
    assert breakdown.usable_available_quantity == (
        breakdown.usable_quantity - breakdown.reserved_quantity
    )


@given(batches())
def test_usable_lots_hold_only_unreserved_usable_stock_in_fefo_order(
    states: list[BatchState],
) -> None:
    lots = usable_lots(states, AS_OF)
    by_id = {state.batch_id: state for state in states}

    assert (
        sum(lot.units for lot in lots)
        == quantity_breakdown(states, AS_OF).usable_available_quantity
    )
    for lot in lots:
        state = by_id[lot.lot_key]
        assert is_usable(state, AS_OF)
        assert lot.expires_on is not None and lot.expires_on > AS_OF
    keys = [(lot.expires_on, lot.lot_key) for lot in lots]
    assert keys == sorted(keys)  # type: ignore[type-var]


@given(statuses, expiries)
def test_unusable_batch_check_agrees_with_the_usability_rule(
    status: BatchStatus, expires_on: date | None
) -> None:
    state = BatchState("b", "LOT", expires_on, 10, 0, status)
    failure = unusable_batch_check(
        batch_number="LOT", status=status, expires_on=expires_on, as_of=AS_OF
    )
    assert (failure is None) == is_usable(state, AS_OF)
    if failure is not None and status is not BatchStatus.AVAILABLE:
        assert failure.check == "batch_status"  # B5 is reported before B1


@given(
    st.lists(st.integers(min_value=0, max_value=200), max_size=8),
    st.integers(min_value=0, max_value=1500),
)
def test_truncate_never_exceeds_the_requested_quantity_or_any_allocation(
    takes: list[int], quantity: int
) -> None:
    allocations = [
        Allocation(
            BatchState(
                f"b{index}",
                f"LOT-{index}",
                AS_OF + timedelta(days=30),
                take,
                0,
                BatchStatus.AVAILABLE,
            ),
            AS_OF + timedelta(days=30),
            take,
            take,
        )
        for index, take in enumerate(takes)
    ]
    taken = truncate(allocations, quantity)

    assert sum(taken.values()) == min(quantity, sum(takes))
    for allocation in allocations:
        assert 0 <= taken.get(allocation.batch.batch_id, 0) <= allocation.take
    # FEFO order is preserved: a later allocation is used only once earlier ones are exhausted.
    seen_partial = False
    for allocation in allocations:
        used = taken.get(allocation.batch.batch_id, 0)
        if seen_partial:
            assert used == 0
        if used < allocation.take:
            seen_partial = True


@settings(max_examples=200, deadline=None)
@given(
    st.integers(min_value=1, max_value=5),
    st.lists(
        st.tuples(st.sampled_from(["a", "b", "c"]), st.floats(min_value=0, max_value=4)),
        max_size=60,
    ),
)
def test_rate_limiter_never_allows_more_than_its_budget_within_a_window(
    budget: int, requests: list[tuple[str, float]]
) -> None:
    window = 10.0
    now = [0.0]
    limiter = SlidingWindowRateLimiter(
        max_requests=budget, window_seconds=window, time_fn=lambda: now[0]
    )
    allowed: dict[str, list[float]] = defaultdict(list)
    for key, step in requests:
        now[0] += step
        if limiter.allow(key):
            allowed[key].append(now[0])
    for times in allowed.values():
        for start in times:
            in_window = [moment for moment in times if start <= moment < start + window]
            assert len(in_window) <= budget


addresses = st.one_of(
    st.ip_addresses(v=4).map(str),
    st.ip_addresses(v=6).map(str),
    st.sampled_from(["", "not-an-ip", "unknown", " 10.0.0.1 "]),
)


@given(
    st.one_of(st.none(), addresses),
    st.lists(st.lists(addresses, max_size=4).map(", ".join), max_size=3),
    st.integers(min_value=0, max_value=3),
)
def test_client_ip_is_the_peer_or_a_valid_forwarded_address(
    peer: str | None, headers: list[str], hops: int
) -> None:
    scope = {
        "type": "http",
        "client": (peer, 1) if peer is not None else None,
        "headers": [(b"x-forwarded-for", value.encode()) for value in headers],
    }
    resolved = resolve_client_ip(scope, hops)
    fallback = peer if peer is not None else "unknown"

    if hops == 0:
        assert resolved == fallback
        return
    if resolved != fallback:
        # A forwarded value is used only behind an internal peer, and only as a valid address.
        assert peer is not None
        peer_address = ipaddress.ip_address(peer)
        assert peer_address.is_private or peer_address.is_loopback
        assert str(ipaddress.ip_address(resolved)) == resolved
