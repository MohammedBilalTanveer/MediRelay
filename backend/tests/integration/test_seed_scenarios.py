"""M2: the deterministic seed reconciles, is idempotent and produces the SEED_DATA_SPEC outcomes.

Forecast outcomes are pinned here with the WA-1 engine. Expiry, redistribution, procurement and
scenario outcomes are pinned when those engines land (M5, M6, M9) in their own tests.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, timedelta

import pytest
from alembic import command
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.algorithms.enums import InboundClassification, StockoutRiskLevel
from app.algorithms.forecasting import forecast_stockout, select_supplier_option
from app.algorithms.types import Policy, StockoutForecast
from app.db.session import Database
from app.models import Facility, Medicine
from app.repositories.analytics_inputs import PairInputs, load_pair_inputs
from app.seed.loader import load_seed
from tests.integration.conftest import alembic_config

D = date(2026, 12, 7)

FINGERPRINT_SQL = """
SELECT md5(string_agg(x, '|' ORDER BY x)) FROM (
  SELECT 'f' || id || code || status || has_cold_chain_storage AS x FROM facilities
  UNION ALL SELECT 'b' || id || batch_number || expires_on || on_hand_quantity || '/'
                || reserved_quantity || status FROM inventory_batches
  UNION ALL SELECT 'c' || id || consumption_date || coalesce(quantity_consumed::text, '-')
                || data_status FROM consumption_records
  UNION ALL SELECT 'm' || id || quantity_delta || business_date FROM inventory_movements
  UNION ALL SELECT 't' || id || proposal_code || status FROM transfer_proposals
  UNION ALL SELECT 's' || id || reference_code || status || expected_arrival_date
                FROM incoming_shipments
  UNION ALL SELECT 'l' || id || lead_time_days FROM supplier_lead_times
  UNION ALL SELECT 'a' || id || action FROM audit_logs
) rows
"""


@pytest.fixture(scope="module")
def seeded_db(test_database_url: str) -> Iterator[Database]:
    command.upgrade(alembic_config(test_database_url), "head")
    db = Database(test_database_url)
    with db.session() as session:
        load_seed(session, D)
    yield db
    db.dispose()


@pytest.fixture(scope="module")
def pair_inputs(seeded_db: Database) -> dict[tuple[str, str], PairInputs]:
    with seeded_db.session() as session:
        facilities = {f.id: f.code for f in session.scalars(select(Facility))}
        medicines = {m.id: m.code for m in session.scalars(select(Medicine))}
        inputs = load_pair_inputs(session, D)
    return {(facilities[f], medicines[m]): value for (f, m), value in inputs.items()}


@pytest.fixture(scope="module")
def forecasts(
    pair_inputs: dict[tuple[str, str], PairInputs],
) -> dict[tuple[str, str], StockoutForecast]:
    return {
        key: forecast_stockout(
            as_of=D,
            batches=p.batches,
            consumption=p.consumption,
            inbound=p.inbound,
            supplier_options=p.supplier_options,
            policy=Policy(),
        )
        for key, p in pair_inputs.items()
    }


def _scalar(db: Database, sql: str) -> object:
    with db.session() as session:
        return session.execute(text(sql)).scalar_one()


# --- integrity --------------------------------------------------------------------------------


def test_reference_counts(seeded_db: Database) -> None:
    assert _scalar(seeded_db, "SELECT count(*) FROM facilities") == 15
    assert _scalar(seeded_db, "SELECT count(*) FROM medicines") == 20
    assert _scalar(seeded_db, "SELECT count(*) FROM suppliers") == 4
    assert _scalar(seeded_db, "SELECT count(*) FROM transport_routes") == 72
    assert _scalar(seeded_db, "SELECT count(*) FROM transfer_proposals") == 7
    assert _scalar(seeded_db, "SELECT count(*) FROM incoming_shipments") == 8


def test_ledger_reconciles_i2(seeded_db: Database) -> None:
    mismatches = _scalar(
        seeded_db,
        """
        SELECT count(*) FROM (
          SELECT b.id FROM inventory_batches b
          LEFT JOIN inventory_movements m ON m.inventory_batch_id = b.id
          GROUP BY b.id, b.on_hand_quantity
          HAVING b.on_hand_quantity <> COALESCE(SUM(m.quantity_delta), 0)
        ) bad
        """,
    )
    assert mismatches == 0


def test_reservations_reconcile_t8(seeded_db: Database) -> None:
    mismatches = _scalar(
        seeded_db,
        """
        SELECT count(*) FROM (
          SELECT b.id FROM inventory_batches b
          LEFT JOIN stock_reservations r ON r.inventory_batch_id = b.id AND r.status = 'active'
          GROUP BY b.id, b.reserved_quantity
          HAVING b.reserved_quantity <> COALESCE(SUM(r.quantity), 0)
        ) bad
        """,
    )
    assert mismatches == 0
    assert _scalar(seeded_db, "SELECT sum(reserved_quantity) FROM inventory_batches") == 300


def test_seed_is_idempotent_and_deterministic(seeded_db: Database) -> None:
    before = _scalar(seeded_db, FINGERPRINT_SQL)
    with seeded_db.session() as session:
        summary = load_seed(session, D)
    assert _scalar(seeded_db, FINGERPRINT_SQL) == before
    assert summary.counts["facilities"] == 15
    assert summary.counts["audit_logs"] == _scalar(seeded_db, "SELECT count(*) FROM audit_logs")


def test_no_auth_schema_and_static_attribution(seeded_db: Database) -> None:
    """No-login demo (D-044): no users/roles tables; attribution is static demo metadata."""
    tables = _scalar(
        seeded_db,
        "SELECT count(*) FROM information_schema.tables "
        "WHERE table_schema = 'public' AND table_name IN ('users', 'roles')",
    )
    assert tables == 0
    assert (
        _scalar(
            seeded_db,
            "SELECT count(*) FROM audit_logs WHERE actor_type <> 'seed' AND actor_type <> 'system'",
        )
        == 0
    )
    assert (
        _scalar(seeded_db, "SELECT count(*) FROM transfer_proposals WHERE created_source <> 'seed'")
        == 0
    )
    assert (
        _scalar(
            seeded_db,
            "SELECT count(DISTINCT reviewed_by_label) FROM transfer_proposals "
            "WHERE reviewed_at IS NOT NULL",
        )
        == 1
    )


def test_audit_log_is_append_only(seeded_db: Database) -> None:
    with seeded_db.session() as session:
        with pytest.raises(DBAPIError, match="append-only"):
            session.execute(text("UPDATE audit_logs SET reason = 'tampered'"))
        session.rollback()
        with pytest.raises(DBAPIError, match="append-only"):
            session.execute(text("DELETE FROM audit_logs"))
        session.rollback()
    assert _scalar(seeded_db, "SELECT count(*) FROM audit_logs WHERE reason = 'tampered'") == 0


def test_database_rejects_unknown_actor_type(seeded_db: Database) -> None:
    with seeded_db.session() as session:
        with pytest.raises(IntegrityError, match="actor_type_valid"):
            session.execute(
                text(
                    "INSERT INTO audit_logs (id, actor_type, actor_label, action, entity_type) "
                    "VALUES (gen_random_uuid(), 'admin', 'x', 'X', 'system')"
                )
            )
        session.rollback()


def test_database_rejects_over_reservation(seeded_db: Database) -> None:
    with seeded_db.session() as session:
        with pytest.raises(IntegrityError, match="reserved_within_on_hand"):
            session.execute(
                text(
                    "UPDATE inventory_batches SET reserved_quantity = on_hand_quantity + 1 "
                    "WHERE batch_number = (SELECT min(batch_number) FROM inventory_batches)"
                )
            )
        session.rollback()


# --- scenario state ---------------------------------------------------------------------------


def _batches(pair_inputs: dict[tuple[str, str], PairInputs], facility: str, medicine: str):  # type: ignore[no-untyped-def]
    return pair_inputs[(facility, medicine)].batches


def test_scenario_state(pair_inputs: dict[tuple[str, str], PairInputs]) -> None:
    # S3 near-expiry oxytocin batch at RH01
    assert {b.expires_on for b in _batches(pair_inputs, "NV-RH01", "OXY-10-INJ")} >= {
        D + timedelta(days=28)
    }
    # S4 DH03 metformin: the only batch expires within transport + receiving buffer
    (met,) = _batches(pair_inputs, "NV-DH03", "MET-500-TAB")
    assert met.expires_on == D + timedelta(days=6)
    # S6 CMS07 insulin fully reserved by the approved TRF-2026-0004
    (insulin,) = _batches(pair_inputs, "NV-CMS07", "INS-HUM-100")
    assert (insulin.on_hand, insulin.reserved) == (300, 300)
    assert not _batches(pair_inputs, "NV-CHC04", "INS-HUM-100")
    # S6 only RH01, DH03, PHC06 and CMS07 hold insulin; S7 CRO holders are controlled
    holders = {f for (f, m), p in pair_inputs.items() if m == "INS-HUM-100" and p.batches}
    assert holders == {"NV-RH01", "NV-DH03", "NV-PHC06", "NV-CMS07"}
    cro = {f for (f, m), p in pair_inputs.items() if m == "CRO-1G-INJ" and p.batches}
    assert cro == {"NV-RH01", "NV-DH02", "NV-CHC04", "NV-CMS07"}
    # S8 recalled salbutamol batch; extra coverage: quarantined and expired-on-hand batches
    assert {b.status.value for b in _batches(pair_inputs, "NV-DH02", "SAL-100-INH")} == {
        "recalled",
        "available",
    }
    assert "quarantined" in {b.status.value for b in _batches(pair_inputs, "NV-RH01", "RL-500-INF")}
    assert D - timedelta(days=3) in {
        b.expires_on for b in _batches(pair_inputs, "NV-CHC04", "ORS-SACH")
    }
    # S10 one ALU batch with 600 available and two proposed transfers of 400 against it
    (alu,) = _batches(pair_inputs, "NV-CMS07", "ALU-20-120")
    assert alu.available == 600
    proposed = [
        e
        for key in (("NV-CHC04", "ALU-20-120"), ("NV-CHC05", "ALU-20-120"))
        for e in pair_inputs[key].inbound
        if e.transfer_status is not None and e.transfer_status.value == "proposed"
    ]
    assert [(e.quantity, e.lot_key) for e in proposed] == [(400, alu.batch_id)] * 2
    # AMX-250-SUS is a different presentation stocked at DH02 (never matched to AMX-500-CAP)
    assert _batches(pair_inputs, "NV-DH02", "AMX-250-SUS")


def test_supplier_option_selection_l1(pair_inputs: dict[tuple[str, str], PairInputs]) -> None:
    met = select_supplier_option(pair_inputs[("NV-DH02", "MET-500-TAB")].supplier_options, D)
    assert met is not None
    assert (met.supplier_code, met.lead_time_days) == ("SUP-A", 14)  # expired SUP-B row ignored
    amx = select_supplier_option(pair_inputs[("NV-DH02", "AMX-500-CAP")].supplier_options, D)
    assert amx is not None
    assert amx.supplier_code == "SUP-A"  # inactive SUP-D (5 d) skipped
    insulin = select_supplier_option(pair_inputs[("NV-DH03", "INS-HUM-100")].supplier_options, D)
    assert insulin is not None
    assert (insulin.supplier_code, insulin.pack_size, insulin.minimum_order_quantity) == (
        "SUP-C",
        10,
        50,
    )
    assert pair_inputs[("NV-CHC05", "MGS-500-INJ")].supplier_options == ()


# --- forecast outcomes (WA-1 engine on seeded data) --------------------------------------------

EXPECTED_FORECASTS = [
    # facility, medicine, risk, days_until_stockout, required reason codes, required warnings
    ("NV-CHC04", "AMX-500-CAP", "critical", 2, {"STOCKOUT_WITHIN_CRITICAL_WINDOW"}, set()),
    ("NV-CHC05", "PCM-500-TAB", "critical", 3, {"STOCKOUT_WITHIN_CRITICAL_WINDOW"},
     {"INBOUND_OVERDUE"}),
    ("NV-RH01", "PCM-500-TAB", "high", 20, {"STOCKOUT_WITHIN_LEAD_TIME_AND_BUFFER"}, set()),
    ("NV-DH02", "OXY-10-INJ", "critical", 6, {"STOCKOUT_WITHIN_CRITICAL_WINDOW"}, set()),
    ("NV-RH01", "OXY-10-INJ", "low", None, {"NO_STOCKOUT_WITHIN_HORIZON"}, set()),
    ("NV-DH03", "MET-500-TAB", "critical", 6, {"STOCKOUT_WITHIN_CRITICAL_WINDOW"}, set()),
    ("NV-DH02", "MET-500-TAB", "medium", 26,
     {"STOCKOUT_WITHIN_HORIZON", "BELOW_REORDER_POINT", "CONFIRMED_INBOUND_APPLIED"}, set()),
    ("NV-DH03", "INS-HUM-100", "critical", 3, {"STOCKOUT_BEFORE_REPLENISHMENT_POSSIBLE"}, set()),
    ("NV-CHC04", "INS-HUM-100", "critical", 0, {"ZERO_USABLE_STOCK"}, set()),
    ("NV-RH01", "CRO-1G-INJ", "critical", 8, {"STOCKOUT_BEFORE_REPLENISHMENT_POSSIBLE"}, set()),
    ("NV-CHC05", "ZNC-20-DTB", "unknown", None,
     {"INSUFFICIENT_DEMAND_HISTORY", "NO_VALID_POSITIVE_DEMAND_BASELINE"}, set()),
    ("NV-CHC04", "ENA-5-TAB", "low", None, {"ZERO_OBSERVED_DEMAND"}, set()),
    ("NV-RH01", "AML-5-TAB", "low", None, set(), {"IMPUTED_DAYS_EXCLUDED"}),
    ("NV-CHC05", "MGS-500-INJ", "high", 30, set(), {"LEAD_TIME_UNKNOWN"}),
    ("NV-CHC04", "ALU-20-120", "critical", 5, set(), set()),
    ("NV-CHC05", "ALU-20-120", "critical", 4, set(), set()),
    ("NV-CHC04", "PCM-500-TAB", "medium", None, {"CONFIRMED_INBOUND_APPLIED"}, set()),
]  # fmt: skip


@pytest.mark.parametrize(
    ("facility", "medicine", "risk", "days_until", "reasons", "warnings"), EXPECTED_FORECASTS
)
def test_seeded_forecast_outcomes(
    forecasts: dict[tuple[str, str], StockoutForecast],
    facility: str,
    medicine: str,
    risk: str,
    days_until: int | None,
    reasons: set[str],
    warnings: set[str],
) -> None:
    forecast = forecasts[(facility, medicine)]
    assert forecast.risk_level.value == risk
    assert forecast.days_until_stockout == days_until
    assert reasons <= {code.value for code in forecast.reason_codes}
    assert warnings <= {w.code.value for w in forecast.warnings}


def test_seeded_risk_distribution(forecasts: dict[tuple[str, str], StockoutForecast]) -> None:
    by_level: dict[StockoutRiskLevel, set[tuple[str, str]]] = {}
    for key, forecast in forecasts.items():
        by_level.setdefault(forecast.risk_level, set()).add(key)
    assert by_level[StockoutRiskLevel.CRITICAL] == {
        ("NV-CHC04", "AMX-500-CAP"),
        ("NV-CHC04", "INS-HUM-100"),
        ("NV-CHC04", "ALU-20-120"),
        ("NV-CHC05", "PCM-500-TAB"),
        ("NV-CHC05", "OXY-10-INJ"),
        ("NV-CHC05", "ALU-20-120"),
        ("NV-CMS07", "INS-HUM-100"),
        ("NV-DH02", "OXY-10-INJ"),
        ("NV-DH03", "INS-HUM-100"),
        ("NV-DH03", "MET-500-TAB"),
        ("NV-RH01", "CRO-1G-INJ"),
        # Southmoor / Tidewater (D-060)
        ("SM-CHC03", "AMX-500-CAP"),
        ("SM-DH02", "ORS-SACH"),
        ("TW-CHC02", "PCM-500-TAB"),
        ("TW-DH01", "OXY-10-INJ"),
    }
    assert by_level[StockoutRiskLevel.UNKNOWN] == {("NV-CHC05", "ZNC-20-DTB")}
    assert len(by_level[StockoutRiskLevel.HIGH]) == 4  # + SM-DH02 x AMX (D-060)
    assert len(by_level[StockoutRiskLevel.MEDIUM]) == 5  # + TW-DH01 x PCM (D-060)
    assert len(forecasts) == 271


def test_inbound_classification_on_seeded_data(
    forecasts: dict[tuple[str, str], StockoutForecast],
) -> None:
    def classes(facility: str, medicine: str) -> list[tuple[str, bool]]:
        return [
            (c.classification.value, c.counted) for c in forecasts[(facility, medicine)].inbound
        ]

    # Approved, not dispatched -> conditional, never counted (Q10)
    assert classes("NV-CHC04", "INS-HUM-100") == [(InboundClassification.CONDITIONAL.value, False)]
    # Planned shipment -> proposed, never counted (Q11)
    assert classes("NV-RH01", "CRO-1G-INJ") == [(InboundClassification.PROPOSED.value, False)]
    # Dispatched transfer -> counted at its expected arrival date (Q8/Q9)
    assert ("confirmed", True) in classes("NV-CHC04", "PCM-500-TAB")
    # Confirmed shipment past its date -> overdue, not counted (Q12)
    assert classes("NV-CHC05", "PCM-500-TAB") == [("overdue", False)]
    # Delayed shipment keeps counting at its current expected date (Q9)
    assert ("confirmed", True) in classes("NV-DH02", "MET-500-TAB")
    assert len(classes("NV-DH02", "MET-500-TAB")) == 2
