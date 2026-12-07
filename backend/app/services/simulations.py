"""Scenario simulator service (SC1-SC7): live data -> immutable snapshot -> pure engines.

Nothing here writes to live inventory tables. A run adds one `scenario_runs` row and one audit
row; reads never write.
"""

from __future__ import annotations

import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms import scenario as sc
from app.algorithms.enums import (
    AlgorithmVersion,
    CandidateStatus,
    CreatedSource,
    FacilityStatus,
    ReasonCode,
    RouteStatus,
    ScenarioEventType,
    StockoutRiskLevel,
    StorageRequirement,
)
from app.algorithms.redistribution import FacilityInfo, MedicineInfo, PairData, RouteInfo
from app.algorithms.types import DomainWarning, Policy
from app.api.pagination import count_rows
from app.core.clock import Clock
from app.core.demo import DEMO_OPERATOR_LABEL
from app.core.errors import BusinessValidationError, NotFoundError
from app.models import (
    Facility,
    IncomingShipment,
    InventoryBatch,
    Medicine,
    ScenarioRun,
    TransportRoute,
)
from app.repositories.analytics_inputs import load_pair_inputs
from app.schemas import simulations as sch
from app.schemas.refs import FacilityRef, MedicineRef, Page, RiskCounts
from app.schemas.workflow import TransferCreate, TransferDetail, TransferItemIn
from app.services import transfers as transfer_svc
from app.services.audit import write_audit
from app.services.forecasting import analytics_meta
from app.services.redistribution import redistribution_options
from app.services.refs import load_refs

ALGORITHM_VERSION = AlgorithmVersion.SCENARIO
ENTITY = "scenario_run"

SIM_ASSUMPTIONS: tuple[str, ...] = (
    "Baseline and scenario run the same stockout, expiry, procurement and redistribution engines "
    "on isolated snapshots of live data; the live ledger is never modified (SC1-SC3).",
    "demand_surge multiplies recorded daily consumption (rounded up) for the whole horizon.",
    "facility_outage closes the facility (never a donor or valid recipient) and makes all its "
    "routes unavailable; its own demand continues.",
    "Recommended actions are evaluated only for critical/high pairs; unit counts are summed per "
    "medicine, never across medicines.",
)


# --- snapshot (SC1) --------------------------------------------------------------------


def build_snapshot(session: Session, as_of: date) -> sc.NetworkSnapshot:
    facilities = tuple(
        FacilityInfo(str(f.id), f.code, FacilityStatus(f.status), f.has_cold_chain_storage)
        for f in session.scalars(select(Facility).order_by(Facility.code))
    )
    medicines = tuple(
        MedicineInfo(
            str(m.id),
            StorageRequirement(m.storage_requirement),
            bool(all(v and v.strip() for v in (m.strength, m.dosage_form, m.route, m.base_unit))),
        )
        for m in session.scalars(select(Medicine).order_by(Medicine.code))
    )
    routes = tuple(
        sc.SnapshotRoute(
            str(r.from_facility_id),
            str(r.to_facility_id),
            RouteInfo(str(r.id), r.transit_days, r.cold_chain_capable, RouteStatus(r.status)),
        )
        for r in session.scalars(
            select(TransportRoute).order_by(
                TransportRoute.from_facility_id, TransportRoute.to_facility_id, TransportRoute.id
            )
        )
    )
    pairs = tuple(
        sc.SnapshotPair(
            str(key[0]),
            str(key[1]),
            PairData(p.batches, p.consumption, p.inbound, p.supplier_options),
        )
        for key, p in load_pair_inputs(session, as_of).items()
    )
    return sc.NetworkSnapshot(as_of, facilities, medicines, routes, pairs)


# --- events ------------------------------------------------------------------------------


def _to_engine(event: sch.ScenarioEventIn) -> sc.ScenarioEvent:
    if isinstance(event, sch.DemandSurgeEvent):
        return sc.DemandSurge(
            str(event.facility_id), str(event.medicine_id), Decimal(str(event.multiplier))
        )
    if isinstance(event, sch.SupplierDelayEvent):
        return sc.SupplierDelay(str(event.shipment_id), event.delay_days)
    if isinstance(event, sch.FacilityOutageEvent):
        return sc.FacilityOutage(str(event.facility_id))
    if isinstance(event, sch.BatchRecallEvent):
        return sc.BatchRecall(str(event.batch_id))
    return sc.RouteDisruption(str(event.route_id), event.mode, event.extra_days)


def _require_exist(session: Session, events: list[sch.ScenarioEventIn]) -> None:
    """Absent ids are 404 NOT_FOUND (contract 1.1); applicability problems are 422."""
    checks: list[tuple[type[Any], uuid.UUID, str]] = []
    for e in events:
        if isinstance(e, sch.DemandSurgeEvent):
            checks += [(Facility, e.facility_id, "Facility"), (Medicine, e.medicine_id, "Medicine")]
        elif isinstance(e, sch.SupplierDelayEvent):
            checks.append((IncomingShipment, e.shipment_id, "Shipment"))
        elif isinstance(e, sch.FacilityOutageEvent):
            checks.append((Facility, e.facility_id, "Facility"))
        elif isinstance(e, sch.BatchRecallEvent):
            checks.append((InventoryBatch, e.batch_id, "Batch"))
        else:
            checks.append((TransportRoute, e.route_id, "Route"))
    for model, pk, label in checks:
        if session.get(model, pk) is None:
            raise NotFoundError(f"{label} not found.", details={"id": str(pk)})


# --- results (de)serialisation -----------------------------------------------------------


def _action_doc(a: sc.RecommendedAction) -> dict[str, Any]:
    return {"type": a.type, "donor_id": a.donor_id, "quantity": a.quantity}


def _outcome_doc(o: sc.PairOutcome) -> dict[str, Any]:
    return {
        "risk": o.risk_level.value,
        "stockout_date": o.stockout_date.isoformat() if o.stockout_date else None,
        "days_of_cover": (
            float(o.days_of_cover.quantize(Decimal("0.01")))
            if o.days_of_cover is not None
            else None
        ),
        "unmet": o.unmet_units,
        "residual": o.expiry_residual_units,
        "procurement": o.procurement_units,
        "action": _action_doc(o.action),
    }


def _results_doc(
    baseline: sc.Evaluation, scenario: sc.Evaluation, horizon_days: int
) -> dict[str, Any]:
    pairs = [
        {
            "facility_id": b.facility_id,
            "medicine_id": b.medicine_id,
            "baseline": _outcome_doc(b),
            "scenario": _outcome_doc(s),
            "changed": sc.is_changed(b, s),
            "newly_critical_or_high": sc.is_newly_critical_or_high(b, s),
        }
        for b, s in zip(baseline.outcomes, scenario.outcomes, strict=True)
    ]
    warnings = {w.code.value: w.message for w in (*baseline.warnings, *scenario.warnings)}
    return {"horizon_days": horizon_days, "pairs": pairs, "warnings": warnings}


# --- run (SC2-SC5) -----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ComputedRun:
    """Result of evaluating a scenario in memory; nothing has been persisted."""

    as_of: date
    events: list[sc.ScenarioEvent]
    horizon_days: int
    baseline_snapshot: sc.NetworkSnapshot
    results: dict[str, Any]


def compute_run(
    session: Session, clock: Clock, policy: Policy, body: sch.ScenarioRunCreate
) -> ComputedRun:
    """SC1-SC5 without any write: used by `run_scenario` and the read-only assistant tool."""
    as_of = clock.today()
    _require_exist(session, body.events)
    events = [_to_engine(e) for e in body.events]
    try:
        sc.validate_events(events, policy.max_scenario_events)
        sc.validate_horizon(body.horizon_days)
        baseline_snap = build_snapshot(session, as_of)
        sc.check_references(baseline_snap, events)
        scenario_snap = sc.apply_events(baseline_snap, events)
    except sc.ScenarioValidationError as exc:
        raise BusinessValidationError(str(exc), code="VALIDATION_ERROR") from exc

    baseline = sc.evaluate_snapshot(baseline_snap, policy, body.horizon_days)
    scenario = sc.evaluate_snapshot(scenario_snap, policy, body.horizon_days)
    results = _results_doc(baseline, scenario, body.horizon_days)
    results["results_sha256"] = sc.sha256_hex(results)
    return ComputedRun(as_of, events, body.horizon_days, baseline_snap, results)


def run_scenario(
    session: Session, clock: Clock, policy: Policy, body: sch.ScenarioRunCreate
) -> uuid.UUID:
    computed = compute_run(session, clock, policy, body)
    as_of, events, baseline_snap, results = (
        computed.as_of,
        computed.events,
        computed.baseline_snapshot,
        computed.results,
    )
    snapshot_doc = sc.snapshot_document(baseline_snap)

    run_id = uuid.uuid4()
    row = ScenarioRun(
        id=run_id,
        name=body.name,
        scenario_type=events[0].type.value,
        input_parameters={
            "as_of": as_of.isoformat(),
            "horizon_days": body.horizon_days,
            "events": [e.model_dump(mode="json") for e in body.events],
            "created_by": DEMO_OPERATOR_LABEL,
        },
        baseline_snapshot=snapshot_doc,
        snapshot_sha256=sc.sha256_hex(snapshot_doc),
        simulation_results=results,
        algorithm_version=ALGORITHM_VERSION.value,
        created_source=CreatedSource.DEMO_UI.value,
    )
    session.add(row)
    write_audit(
        session,
        clock,
        action="SCENARIO_RUN_CREATED",
        entity_type=ENTITY,
        entity_id=run_id,
        before=None,
        after={
            "name": body.name,
            "event_types": [e.type.value for e in events],
            "snapshot_sha256": row.snapshot_sha256,
            "live_inventory_unchanged": True,
        },
    )
    session.commit()
    return run_id


# --- reads -------------------------------------------------------------------------------


def _event_types(row: ScenarioRun) -> list[ScenarioEventType]:
    seen = dict.fromkeys(ScenarioEventType(e["type"]) for e in row.input_parameters["events"])
    return list(seen)


def run_summary(row: ScenarioRun) -> sch.ScenarioRunSummary:
    return sch.ScenarioRunSummary(
        id=row.id,
        name=row.name,
        as_of=date.fromisoformat(row.input_parameters["as_of"]),
        event_types=_event_types(row),
        created_source=CreatedSource(row.created_source),
        created_at=row.created_at,
    )


def run_detail(row: ScenarioRun) -> sch.ScenarioRun:
    s = run_summary(row)
    return sch.ScenarioRun(
        **s.model_dump(),
        events=row.input_parameters["events"],
        horizon_days=row.input_parameters["horizon_days"],
        algorithm_version=row.algorithm_version,
        snapshot_sha256=row.snapshot_sha256,
        results_sha256=row.simulation_results["results_sha256"],
    )


def get_run(session: Session, scenario_id: uuid.UUID) -> ScenarioRun:
    row = session.get(ScenarioRun, scenario_id)
    if row is None:
        raise NotFoundError("Scenario run not found.")
    return row


def list_runs(
    session: Session, offset: int, page_size: int, page: int
) -> Page[sch.ScenarioRunSummary]:
    stmt = select(ScenarioRun).order_by(ScenarioRun.created_at.desc(), ScenarioRun.id)
    total = count_rows(session, stmt)
    rows = session.scalars(stmt.offset(offset).limit(page_size))
    return Page[sch.ScenarioRunSummary](
        items=[run_summary(r) for r in rows], total=total, page=page, page_size=page_size
    )


def _counts(levels: list[str]) -> RiskCounts:
    c = Counter(levels)
    return RiskCounts(**{lv.value: c.get(lv.value, 0) for lv in StockoutRiskLevel})


def _action_out(
    doc: dict[str, Any], facilities: dict[uuid.UUID, FacilityRef]
) -> sch.RecommendedActionOut:
    donor = facilities.get(uuid.UUID(doc["donor_id"])) if doc["donor_id"] else None
    return sch.RecommendedActionOut(type=doc["type"], donor=donor, quantity=doc["quantity"])


def comparison(session: Session, policy: Policy, scenario_id: uuid.UUID) -> sch.ScenarioComparison:
    row = get_run(session, scenario_id)
    facilities, medicines = load_refs(session)
    as_of = date.fromisoformat(row.input_parameters["as_of"])
    return comparison_from_results(facilities, medicines, policy, row.simulation_results, as_of)


def comparison_from_results(
    facilities: dict[uuid.UUID, FacilityRef],
    medicines: dict[uuid.UUID, MedicineRef],
    policy: Policy,
    res: dict[str, Any],
    as_of: date,
) -> sch.ScenarioComparison:
    """Comparison document from a results doc (persisted run or in-memory evaluation)."""
    pairs: list[dict[str, Any]] = res["pairs"]

    per_med: dict[uuid.UUID, list[int]] = {}
    per_fac: dict[uuid.UUID, tuple[list[str], list[str]]] = {}
    changed: list[sch.ChangedPair] = []
    for p in pairs:
        fid, mid = uuid.UUID(p["facility_id"]), uuid.UUID(p["medicine_id"])
        b, s = p["baseline"], p["scenario"]
        acc = per_med.setdefault(mid, [0] * 6)
        for i, k in enumerate(("unmet", "residual", "procurement")):
            acc[2 * i] += b[k]
            acc[2 * i + 1] += s[k]
        fb, fs = per_fac.setdefault(fid, ([], []))
        fb.append(b["risk"])
        fs.append(s["risk"])
        if p["changed"]:
            changed.append(
                sch.ChangedPair(
                    facility=facilities[fid],
                    medicine=medicines[mid],
                    baseline_risk=StockoutRiskLevel(b["risk"]),
                    scenario_risk=StockoutRiskLevel(s["risk"]),
                    baseline_stockout_date=_d(b["stockout_date"]),
                    scenario_stockout_date=_d(s["stockout_date"]),
                    recommended_action=_action_out(s["action"], facilities),
                    baseline_recommended_action=_action_out(b["action"], facilities),
                    baseline_days_of_cover=b["days_of_cover"],
                    scenario_days_of_cover=s["days_of_cover"],
                    baseline_unmet_units=b["unmet"],
                    scenario_unmet_units=s["unmet"],
                    baseline_expiry_residual_units=b["residual"],
                    scenario_expiry_residual_units=s["residual"],
                )
            )
    changed.sort(key=lambda c: (c.facility.code, c.medicine.code))
    warnings = [DomainWarning(_code(k), v) for k, v in res["warnings"].items()]
    base_meta = analytics_meta(as_of, ALGORITHM_VERSION, policy, warnings=warnings)
    meta = base_meta.model_copy(update={"assumptions": [*base_meta.assumptions, *SIM_ASSUMPTIONS]})
    return sch.ScenarioComparison(
        meta=meta,
        summary=sch.ComparisonSummary(
            pairs_evaluated=len(pairs),
            changed_pairs=len(changed),
            newly_critical_or_high=sum(1 for p in pairs if p["newly_critical_or_high"]),
        ),
        risk_counts=sch.RiskCountsPair(
            baseline=_counts([p["baseline"]["risk"] for p in pairs]),
            scenario=_counts([p["scenario"]["risk"] for p in pairs]),
        ),
        per_medicine=[
            sch.PerMedicineEffect(
                medicine=medicines[mid],
                baseline_unmet_units=v[0],
                scenario_unmet_units=v[1],
                baseline_expiry_residual_units=v[2],
                scenario_expiry_residual_units=v[3],
                baseline_procurement_units=v[4],
                scenario_procurement_units=v[5],
            )
            for mid, v in sorted(per_med.items(), key=lambda kv: medicines[kv[0]].code)
        ],
        facility_effects=[
            sch.FacilityEffect(
                facility=facilities[fid], baseline=_counts(v[0]), scenario=_counts(v[1])
            )
            for fid, v in sorted(per_fac.items(), key=lambda kv: facilities[kv[0]].code)
        ],
        changed_pairs=changed,
    )


def _d(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def _code(value: str) -> ReasonCode:
    return ReasonCode(value)


# --- SC7 ---------------------------------------------------------------------------------


def create_proposal(
    session: Session,
    clock: Clock,
    policy: Policy,
    scenario_id: uuid.UUID,
    body: sch.ScenarioProposalCreate,
) -> TransferDetail:
    """Re-run redistribution and T2 on LIVE data; scenario numbers are never reused."""
    get_run(session, scenario_id)
    as_of = clock.today()
    options = redistribution_options(
        session, as_of, policy, body.recipient_facility_id, body.medicine_id, None
    )
    candidate = next(
        (
            c
            for c in options.candidates
            if c.donor.id == body.donor_facility_id
            and c.status is CandidateStatus.FEASIBLE
            and c.transfer_quantity > 0
        ),
        None,
    )
    if candidate is None:
        raise BusinessValidationError(
            "Live data no longer supports a transfer from this donor.",
            details={"reason_codes": ["NO_FEASIBLE_DONOR_ON_LIVE_DATA"], "failed_checks": []},
        )
    create = TransferCreate(
        donor_facility_id=body.donor_facility_id,
        recipient_facility_id=body.recipient_facility_id,
        medicine_id=body.medicine_id,
        items=[
            TransferItemIn(inventory_batch_id=b.batch_id, quantity=b.quantity)
            for b in candidate.batches
            if b.quantity > 0
        ],
        notes=f"From scenario run {scenario_id}; revalidated on live data.",
    )
    pid = transfer_svc.create_transfer(session, clock, policy, create)
    facilities, medicines = load_refs(session)
    return transfer_svc.transfer_detail(session, clock, policy, pid, facilities, medicines)
