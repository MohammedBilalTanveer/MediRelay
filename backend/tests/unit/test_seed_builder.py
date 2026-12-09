"""The seed plan is pure and deterministic (SEED_DATA_SPEC §1) — no database needed."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, timedelta

from app.seed.builder import HISTORY_DAYS, build_seed_plan, seed_id
from app.seed.reference import DEMO_ORGANIZATION_ID
from app.seed.scenarios import EXPLICIT_PAIRS, SPARSE_OBSERVED

D = date(2026, 12, 7)


def test_plan_is_deterministic() -> None:
    assert build_seed_plan(D).rows == build_seed_plan(D).rows


def test_ids_are_stable_and_dates_follow_the_business_date() -> None:
    plan = build_seed_plan(D)
    shifted = build_seed_plan(D + timedelta(days=1))
    assert plan.facility_ids["NV-RH01"] == seed_id("facility", "NV-RH01")
    batches = {row["id"]: row for row in plan.rows["inventory_batches"]}
    for row in shifted.rows["inventory_batches"]:
        assert row["expires_on"] == batches[row["id"]]["expires_on"] + timedelta(days=1)
        assert row["on_hand_quantity"] == batches[row["id"]]["on_hand_quantity"]


def test_no_account_tables_in_plan() -> None:
    plan = build_seed_plan(D)
    assert "users" not in plan.rows
    assert "roles" not in plan.rows


def test_facilities_are_scoped_to_the_demo_organization() -> None:
    plan = build_seed_plan(D)
    assert plan.rows["facilities"]
    assert {row["organization_id"] for row in plan.rows["facilities"]} == {DEMO_ORGANIZATION_ID}


def test_consumption_history_window_and_uniqueness() -> None:
    plan = build_seed_plan(D)
    days = Counter(
        (r["facility_id"], r["medicine_id"], r["consumption_date"])
        for r in plan.rows["consumption_records"]
    )
    assert max(days.values()) == 1
    dates = {r["consumption_date"] for r in plan.rows["consumption_records"]}
    assert min(dates) == D - timedelta(days=HISTORY_DAYS)
    assert max(dates) == D - timedelta(days=1)  # never on or after the business date (F1)
    for row in plan.rows["consumption_records"]:
        if row["data_status"] == "missing":
            assert row["quantity_consumed"] is None
        else:
            assert row["quantity_consumed"] is not None
            assert row["quantity_consumed"] >= 0


def test_sparse_history_pair_has_only_three_observed_days() -> None:
    plan = build_seed_plan(D)
    key = (plan.facility_ids["NV-CHC05"], plan.medicine_ids["ZNC-20-DTB"])
    rows = [
        r for r in plan.rows["consumption_records"] if (r["facility_id"], r["medicine_id"]) == key
    ]
    observed = sorted(
        (D - r["consumption_date"]).days for r in rows if r["data_status"] == "observed"
    )
    assert observed == sorted(SPARSE_OBSERVED)


def test_every_explicit_pair_and_batch_is_seeded() -> None:
    plan = build_seed_plan(D)
    for pair in EXPLICIT_PAIRS:
        for batch in pair.batches:
            row = plan.batch_rows[f"{pair.facility}|{pair.medicine}|{batch.key}"]
            assert row["on_hand_quantity"] == batch.quantity
            assert row["expires_on"] == D + timedelta(days=batch.expires_in_days)
            assert row["status"] == batch.status.value
            assert row["manufactured_on"] < row["expires_on"]


def test_routes_are_complete_and_flag_cold_chain_and_availability() -> None:
    plan = build_seed_plan(D)
    routes = plan.rows["transport_routes"]
    assert len(routes) == 72  # Northvale complete (42) + 2 regions x 12 + 3 trunk links x 2
    no_cold = {plan.facility_ids[c] for c in ("NV-CHC05", "SM-PHC04", "TW-CHC03")}
    chc05 = plan.facility_ids["NV-CHC05"]
    unavailable = [r for r in routes if r["status"] == "unavailable"]
    assert [(r["from_facility_id"], r["to_facility_id"]) for r in unavailable] == [
        (plan.facility_ids["NV-DH02"], chc05)
    ]
    for route in routes:
        touches = bool(no_cold & {route["from_facility_id"], route["to_facility_id"]})
        assert route["cold_chain_capable"] is (not touches)
        assert 1 <= route["transit_days"] <= 3


def test_plan_ledger_and_reservations_reconcile() -> None:
    plan = build_seed_plan(D)
    deltas: dict[object, int] = defaultdict(int)
    for movement in plan.rows["inventory_movements"]:
        deltas[movement["inventory_batch_id"]] += movement["quantity_delta"]
    active: dict[object, int] = defaultdict(int)
    for reservation in plan.rows["stock_reservations"]:
        if reservation["status"] == "active":
            active[reservation["inventory_batch_id"]] += reservation["quantity"]
    for batch in plan.rows["inventory_batches"]:
        assert deltas[batch["id"]] == batch["on_hand_quantity"]  # I2
        assert active[batch["id"]] == batch["reserved_quantity"]  # T8
        assert 0 <= batch["reserved_quantity"] <= batch["on_hand_quantity"]


def test_received_batches_keep_identity_t7() -> None:
    plan = build_seed_plan(D)
    received = [
        b
        for b in plan.rows["inventory_batches"]
        if b["source_reference"] != ("seed:opening-balance")
    ]
    assert {b["source_reference"] for b in received} == {"TRF-2026-0001", "TRF-2026-0002"}
    by_number = defaultdict(list)
    for batch in plan.rows["inventory_batches"]:
        by_number[batch["batch_number"]].append(batch)
    for batch in received:
        donor, recipient = sorted(by_number[batch["batch_number"]], key=lambda b: b is batch)
        assert recipient is batch
        assert donor["expires_on"] == batch["expires_on"]
        assert donor["medicine_id"] == batch["medicine_id"]
        assert donor["facility_id"] != batch["facility_id"]


def test_history_uses_static_demo_attribution() -> None:
    plan = build_seed_plan(D)
    for proposal in plan.rows["transfer_proposals"]:
        assert proposal["created_source"] == "seed"
        expected = "Demo Operator — simulated" if proposal["reviewed_at"] else None
        assert proposal["reviewed_by_label"] == expected
    assert {row["actor_type"] for row in plan.rows["audit_logs"]} == {"seed"}
    actions = Counter(row["action"] for row in plan.rows["audit_logs"])
    assert actions["TRANSFER_PROPOSED"] == 7
    assert actions["TRANSFER_REJECTED"] == 1
    assert actions["TRANSFER_RECEIVED_SIMULATED"] == 2
    assert actions["BATCH_STATUS_CHANGED"] == 2
