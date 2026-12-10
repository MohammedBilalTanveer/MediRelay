"""Write a SeedPlan to PostgreSQL in one transaction, then validate it (SEED_DATA_SPEC §1)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import insert, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.algorithms.enums import ActorType
from app.core.demo import SYSTEM_ACTOR_LABEL
from app.models import Base
from app.seed import scenarios
from app.seed.builder import TABLE_ORDER, build_seed_plan, seed_id

# Every table the seed owns; truncated together so the seed is idempotent.
SEEDED_TABLES = (*TABLE_ORDER, "procurement_proposals", "scenario_runs")


class SeedValidationError(RuntimeError):
    def __init__(self, problems: list[str]) -> None:
        super().__init__("Seed validation failed: " + "; ".join(problems))
        self.problems = problems


@dataclass(frozen=True, slots=True)
class SeedSummary:
    business_date: date
    counts: Mapping[str, int]


def load_seed(session: Session, business_date: date, *, commit: bool = True) -> SeedSummary:
    """Replace all demo data with the deterministic plan for `business_date`; commit on success.

    The caller is responsible for the demo-mode guard. The whole load runs in one transaction:
    any failure (including validation) rolls everything back.
    """
    plan = build_seed_plan(business_date)
    try:
        reset_tables = (table for table in SEEDED_TABLES if table != "facilities")
        session.execute(text(f"TRUNCATE TABLE {', '.join(reset_tables)} RESTART IDENTITY"))
        for table_name in TABLE_ORDER:
            rows = plan.rows[table_name]
            if rows:
                table = Base.metadata.tables[table_name]
                if table_name == "facilities":
                    statement = pg_insert(table).values(rows)
                    statement = statement.on_conflict_do_update(
                        index_elements=[table.c.id],
                        set_={
                            column: getattr(statement.excluded, column)
                            for column in rows[0]
                            if column != "id"
                        },
                    )
                    session.execute(statement)
                else:
                    session.execute(insert(table), rows)
        session.execute(
            insert(Base.metadata.tables["audit_logs"]),
            [
                {
                    "id": seed_id("audit", f"seed|{business_date}"),
                    "actor_type": ActorType.SYSTEM.value,
                    "actor_label": SYSTEM_ACTOR_LABEL,
                    "action": "DEMO_DATA_SEEDED",
                    "entity_type": "system",
                    "entity_id": None,
                    "before_state": None,
                    "after_state": {
                        "business_date": business_date.isoformat(),
                        "counts": plan.counts(),
                    },
                    "reason": "Deterministic synthetic demo seed (APP_MODE=demo).",
                }
            ],
        )
        counts = validate_seed(session)
        if commit:
            session.commit()
    except Exception:
        session.rollback()
        raise
    return SeedSummary(business_date=business_date, counts=counts)


def _scalar_rows(session: Session, sql: str, **params: Any) -> list[Any]:
    return list(session.execute(text(sql), params).all())


def _invariant_problems(session: Session) -> list[str]:
    """I2/T8 ledger and reservation invariants, valid quantities and one record per day."""
    problems: list[str] = []
    ledger = _scalar_rows(
        session,
        """
        SELECT b.batch_number FROM inventory_batches b
        LEFT JOIN inventory_movements m ON m.inventory_batch_id = b.id
        GROUP BY b.id, b.batch_number, b.on_hand_quantity
        HAVING b.on_hand_quantity <> COALESCE(SUM(m.quantity_delta), 0)
        """,
    )
    if ledger:
        problems.append(f"I2 on_hand != sum(movements) for {len(ledger)} batch(es)")
    reservations = _scalar_rows(
        session,
        """
        SELECT b.batch_number FROM inventory_batches b
        LEFT JOIN stock_reservations r
          ON r.inventory_batch_id = b.id AND r.status = 'active'
        GROUP BY b.id, b.batch_number, b.reserved_quantity
        HAVING b.reserved_quantity <> COALESCE(SUM(r.quantity), 0)
        """,
    )
    if reservations:
        problems.append(
            f"T8 reserved != sum(active reservations) for {len(reservations)} batch(es)"
        )
    negatives = _scalar_rows(
        session,
        "SELECT id FROM inventory_batches WHERE on_hand_quantity < 0 OR reserved_quantity < 0 "
        "OR reserved_quantity > on_hand_quantity",
    )
    if negatives:
        problems.append(f"{len(negatives)} batch(es) with invalid quantities")
    duplicates = _scalar_rows(
        session,
        "SELECT facility_id FROM consumption_records "
        "GROUP BY facility_id, medicine_id, consumption_date HAVING count(*) > 1",
    )
    if duplicates:
        problems.append(f"{len(duplicates)} duplicate consumption day(s)")
    return problems


def _scenario_problems(session: Session) -> list[str]:
    """The hand-checked scenario batches, transfers and shipments are present."""
    problems: list[str] = []
    for pair in scenarios.EXPLICIT_PAIRS:
        found = _scalar_rows(
            session,
            "SELECT count(*) FROM inventory_batches b "
            "JOIN facilities f ON f.id = b.facility_id JOIN medicines m ON m.id = b.medicine_id "
            "WHERE f.code = :facility AND m.code = :medicine AND b.source_reference = "
            "'seed:opening-balance'",
            facility=pair.facility,
            medicine=pair.medicine,
        )[0][0]
        if found != len(pair.batches):
            problems.append(f"{pair.facility} x {pair.medicine}: {found} batches seeded")
    for transfer in scenarios.TRANSFERS:
        status = _scalar_rows(
            session,
            "SELECT status FROM transfer_proposals WHERE proposal_code = :code",
            code=transfer.code,
        )
        if not status or status[0][0] != transfer.status.value:
            problems.append(f"transfer {transfer.code} missing or in the wrong status")
    shipments = _scalar_rows(session, "SELECT count(*) FROM incoming_shipments")[0][0]
    if shipments != len(scenarios.SHIPMENTS):
        problems.append("incoming shipments incomplete")
    return problems


def validate_seed(session: Session) -> dict[str, int]:
    """Assert ledger and reservation invariants plus scenario presence; return table counts."""
    problems = _invariant_problems(session) + _scenario_problems(session)
    if problems:
        raise SeedValidationError(problems)
    return {
        table: int(_scalar_rows(session, f"SELECT count(*) FROM {table}")[0][0])  # noqa: S608
        for table in SEEDED_TABLES
    }
