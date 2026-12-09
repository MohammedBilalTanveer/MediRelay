"""Pure transfer item checks shared by proposal validation (T2/T3) and dispatch (T6/T8)."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

import pytest

from app.algorithms.enums import BatchStatus, CandidateStatus, FacilityStatus, ReasonCode
from app.algorithms.redistribution_types import BatchAllocation, DonorCandidate, FacilityInfo
from app.algorithms.transfer_checks import (
    FailedCheck,
    batch_status_reason,
    check_transfer_items,
    check_transfer_total,
    dispatch_item_check,
    unusable_batch_check,
)
from app.algorithms.types import BatchState

D = date(2026, 12, 7)
ARRIVAL = D + timedelta(days=3)
BUFFER = 7


def _batch(
    batch_id: uuid.UUID,
    *,
    expires_in: int = 120,
    on_hand: int = 100,
    reserved: int = 0,
    status: BatchStatus = BatchStatus.AVAILABLE,
) -> BatchState:
    return BatchState(
        batch_id=str(batch_id),
        batch_number=f"B-{str(batch_id)[:4]}",
        expires_on=D + timedelta(days=expires_in),
        on_hand=on_hand,
        reserved=reserved,
        status=status,
    )


def _candidate(
    allocations: dict[uuid.UUID, int],
    *,
    status: CandidateStatus = CandidateStatus.FEASIBLE,
    surplus: int = 500,
    transfer_quantity: int = 300,
) -> DonorCandidate:
    return DonorCandidate(
        donor=FacilityInfo("donor", "DON", FacilityStatus.ACTIVE, True),
        status=status,
        is_preventive=True,
        transfer_quantity=transfer_quantity,
        route=None,
        estimated_transport_days=1,
        estimated_arrival_date=ARRIVAL,
        batches=tuple(
            BatchAllocation(str(batch_id), "B", D + timedelta(days=120), 100, absorbable, 0)
            for batch_id, absorbable in allocations.items()
        ),
        donor_usable_available_before=1000,
        donor_protected_quantity=500,
        donor_surplus=surplus,
        donor_usable_available_after=1000,
        units_rescued_from_expiry=0,
        reason_codes=(),
        warnings=(),
    )


def _unknown(batch_id: uuid.UUID) -> FailedCheck:
    return FailedCheck("batch_exists", ReasonCode.NO_ELIGIBLE_BATCH, f"{batch_id} unknown")


def _checks(failed: list[FailedCheck]) -> list[str]:
    return [f.check for f in failed]


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (BatchStatus.RECALLED, ReasonCode.BATCH_RECALLED),
        (BatchStatus.QUARANTINED, ReasonCode.BATCH_QUARANTINED),
        (BatchStatus.DAMAGED, ReasonCode.BATCH_DAMAGED),
        (BatchStatus.BLOCKED, ReasonCode.BATCH_BLOCKED),
    ],
)
def test_every_unusable_status_maps_to_its_reason_code(
    status: BatchStatus, code: ReasonCode
) -> None:
    assert batch_status_reason(status) is code
    check = unusable_batch_check(batch_number="X", status=status, expires_on=D, as_of=D)
    assert check is not None and check.reason_code is code and check.check == "batch_status"


@pytest.mark.parametrize("expires_on", [None, D, D - timedelta(days=1)])
def test_expired_or_undated_batches_fail_b1(expires_on: date | None) -> None:
    check = unusable_batch_check(
        batch_number="X", status=BatchStatus.AVAILABLE, expires_on=expires_on, as_of=D
    )
    assert check is not None and check.reason_code is ReasonCode.BATCH_EXPIRED


def test_a_batch_expiring_after_the_business_date_is_usable() -> None:
    assert (
        unusable_batch_check(
            batch_number="X",
            status=BatchStatus.AVAILABLE,
            expires_on=D + timedelta(days=1),
            as_of=D,
        )
        is None
    )


def test_items_pass_when_within_available_and_absorbable_units() -> None:
    a = uuid.uuid4()
    failed, total = check_transfer_items(
        [(a, 40)],
        donor_batches={str(a): _batch(a)},
        candidate=_candidate({a: 50}),
        as_of=D,
        receiving_buffer_days=BUFFER,
        unknown_batch=_unknown,
    )
    assert failed == [] and total == 40


def test_item_failures_are_reported_in_request_order() -> None:
    reserved, short_dated, unknown, over = (uuid.uuid4() for _ in range(4))
    batches = {
        str(reserved): _batch(reserved, on_hand=10, reserved=10),
        str(short_dated): _batch(short_dated, expires_in=5),
        str(over): _batch(over, on_hand=20),
    }
    failed, total = check_transfer_items(
        [(reserved, 1), (short_dated, 1), (unknown, 1), (over, 30), (over, 1)],
        donor_batches=batches,
        candidate=_candidate({over: 10}),
        as_of=D,
        receiving_buffer_days=BUFFER,
        unknown_batch=_unknown,
    )
    assert _checks(failed) == [
        "batch_available",
        "batch_shelf_life",
        "batch_exists",
        "item_quantity",
        "item_absorbable",
        "duplicate_item",
    ]
    assert total == 34


def test_a_feasible_engine_result_must_include_every_requested_batch() -> None:
    allocated, extra = uuid.uuid4(), uuid.uuid4()
    failed, _ = check_transfer_items(
        [(extra, 5)],
        donor_batches={str(allocated): _batch(allocated), str(extra): _batch(extra)},
        candidate=_candidate({allocated: 50}),
        as_of=D,
        receiving_buffer_days=BUFFER,
        unknown_batch=_unknown,
    )
    assert _checks(failed) == ["batch_allocation"]


def test_rejected_candidates_skip_the_allocation_membership_check() -> None:
    a = uuid.uuid4()
    failed, _ = check_transfer_items(
        [(a, 5)],
        donor_batches={str(a): _batch(a)},
        candidate=_candidate({}, status=CandidateStatus.REJECTED),
        as_of=D,
        receiving_buffer_days=BUFFER,
        unknown_batch=_unknown,
    )
    assert failed == []


def test_total_is_bounded_by_donor_surplus_before_transfer_quantity() -> None:
    candidate = _candidate({}, surplus=100, transfer_quantity=80)
    assert check_transfer_total(80, candidate) is None
    over_max = check_transfer_total(90, candidate)
    assert over_max is not None and over_max.check == "transfer_quantity"
    over_surplus = check_transfer_total(101, candidate)
    assert over_surplus is not None
    assert over_surplus.reason_code is ReasonCode.DONOR_PROTECTED_STOCK_BREACH


def _dispatch(
    *,
    status: BatchStatus = BatchStatus.AVAILABLE,
    expires_on: date = D + timedelta(days=60),
    on_hand: int = 100,
    reserved: int = 40,
    reservation_quantity: int | None = 40,
) -> FailedCheck | None:
    return dispatch_item_check(
        batch_number="B-1",
        status=status,
        expires_on=expires_on,
        on_hand=on_hand,
        reserved=reserved,
        item_quantity=40,
        reservation_quantity=reservation_quantity,
        as_of=D,
    )


def test_dispatch_accepts_an_exact_active_reservation() -> None:
    assert _dispatch() is None


@pytest.mark.parametrize(
    ("overrides", "check"),
    [
        ({"status": BatchStatus.RECALLED}, "batch_status"),
        ({"expires_on": D}, "batch_expiry"),
        ({"reservation_quantity": None}, "reservation"),
        ({"on_hand": 39}, "reservation"),
        ({"reservation_quantity": 39}, "reservation_quantity"),
        ({"reservation_quantity": 41}, "reservation_quantity"),
        ({"reserved": 39}, "reservation_quantity"),
    ],
)
def test_dispatch_rejects_unusable_batches_and_mismatched_reservations(
    overrides: dict[str, Any], check: str
) -> None:
    failure = _dispatch(**overrides)
    assert failure is not None and failure.check == check
