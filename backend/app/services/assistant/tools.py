"""Read-only assistant tools (D-056): the allowlist of nine functions over existing services.

No tool writes anything: no transfer/procurement workflow call, no ledger change, no audit row.
Every output is bounded (top N rows), JSON-serialisable and built only from service results.
Units are never summed across different medicines.
"""

from __future__ import annotations

import logging
import uuid
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.enums import (
    BatchStatus,
    CandidateStatus,
    ExpiryRiskLevel,
    StockoutRiskLevel,
)
from app.algorithms.expiry import ALLOWED_WINDOWS
from app.algorithms.forecasting import risk_sort_key
from app.algorithms.inventory import is_usable
from app.algorithms.types import BatchState, Policy
from app.core.clock import Clock
from app.core.errors import AppError
from app.models import Facility, InventoryBatch, Medicine
from app.schemas import simulations as sim_sch
from app.schemas.assistant import AssistantEvidence, AssistantLink
from app.schemas.forecast import StockoutRiskRow
from app.schemas.refs import FacilityRef, MedicineRef
from app.services import redistribution as redistribution_svc
from app.services import simulations as simulations_svc
from app.services import stockout
from app.services.expiry import expiry_rows
from app.services.forecasting import forecast_pairs, risk_counts
from app.services.procurement import procurement_rows
from app.services.refs import load_refs

logger = logging.getLogger("medirelay.assistant")

MAX_ROWS = 10
MAX_EVIDENCE_ITEMS = 5


class ToolError(Exception):
    """Expected, client-safe tool failure (unknown id, invalid scenario...)."""


@dataclass(frozen=True, slots=True)
class ToolContext:
    session: Session
    as_of: date
    policy: Policy
    clock: Clock


@dataclass(slots=True)
class ToolResult:
    output: dict[str, Any]
    summary: str
    evidence: list[AssistantEvidence] = field(default_factory=list)
    links: list[AssistantLink] = field(default_factory=list)
    is_error: bool = False


class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class NetworkSummaryInput(ToolInput):
    facility_id: uuid.UUID | None = None


class StockoutRisksInput(ToolInput):
    facility_id: uuid.UUID | None = None
    medicine_id: uuid.UUID | None = None
    risk_level: StockoutRiskLevel | None = None
    limit: int = Field(default=MAX_ROWS, ge=1, le=MAX_ROWS)


class FacilityInventoryInput(ToolInput):
    facility_id: uuid.UUID
    medicine_id: uuid.UUID | None = None


class ExpiryRisksInput(ToolInput):
    facility_id: uuid.UUID | None = None
    medicine_id: uuid.UUID | None = None
    window_days: int = 90
    limit: int = Field(default=MAX_ROWS, ge=1, le=MAX_ROWS)


class RedistributionInput(ToolInput):
    recipient_facility_id: uuid.UUID
    medicine_id: uuid.UUID
    horizon_days: int | None = Field(default=None, ge=7, le=90)


class StrategyInput(ToolInput):
    recipient_facility_id: uuid.UUID
    medicine_id: uuid.UUID
    horizon_days: int = Field(default=30, ge=7, le=90)


class ProcurementInput(ToolInput):
    facility_id: uuid.UUID | None = None
    medicine_id: uuid.UUID | None = None
    limit: int = Field(default=MAX_ROWS, ge=1, le=MAX_ROWS)


class ScenarioInput(ToolInput):
    scenario_type: Literal[
        "demand_surge", "supplier_delay", "facility_outage", "batch_recall", "route_disruption"
    ]
    facility_id: uuid.UUID | None = None
    medicine_id: uuid.UUID | None = None
    multiplier: float | None = None
    shipment_id: uuid.UUID | None = None
    delay_days: int | None = None
    batch_id: uuid.UUID | None = None
    route_id: uuid.UUID | None = None
    mode: Literal["unavailable", "delay"] | None = None
    extra_days: int | None = None
    horizon_days: int = 30


class ExplainInput(ToolInput):
    facility_id: uuid.UUID
    medicine_id: uuid.UUID


# --- helpers -----------------------------------------------------------------------------


def _d(value: date | None) -> str | None:
    return value.isoformat() if value else None


def medicine_label(medicine: MedicineRef) -> str:
    """Name plus strength, without repeating a strength the catalogue name already has."""
    if medicine.strength and medicine.strength.lower() not in medicine.name.lower():
        return f"{medicine.name} {medicine.strength}"
    return medicine.name


def _ev(
    label: str,
    value: str | int | float | None,
    entity_type: str,
    entity_id: uuid.UUID | None,
    as_of: date,
) -> AssistantEvidence:
    return AssistantEvidence(
        label=label, value=value, entity_type=entity_type, entity_id=entity_id, as_of=as_of
    )


def _link(label: str, path: str) -> AssistantLink:
    return AssistantLink(label=label, path=path)


def _require_facility(session: Session, facility_id: uuid.UUID | None) -> None:
    if facility_id is not None and session.get(Facility, facility_id) is None:
        raise ToolError(f"Facility {facility_id} was not found.")


def _require_medicine(session: Session, medicine_id: uuid.UUID | None) -> None:
    if medicine_id is not None and session.get(Medicine, medicine_id) is None:
        raise ToolError(f"Medicine {medicine_id} was not found.")


def _risk_item(row: StockoutRiskRow) -> dict[str, Any]:
    return {
        "facility": row.facility.name,
        "facility_code": row.facility.code,
        "facility_id": str(row.facility.id),
        "medicine": medicine_label(row.medicine),
        "medicine_id": str(row.medicine.id),
        "unit": row.medicine.base_unit,
        "usable_available_quantity": row.usable_available_quantity,
        "adjusted_adc": row.adjusted_adc,
        "days_of_cover": row.days_of_cover,
        "projected_stockout_date": _d(row.projected_stockout_date),
        "days_until_stockout": row.days_until_stockout,
        "lead_time_days": row.lead_time_days,
        "risk_level": row.risk_level.value,
        "data_quality_status": row.data_quality_status.value,
    }


def _risk_rows(
    ctx: ToolContext,
    facility_id: uuid.UUID | None,
    medicine_id: uuid.UUID | None,
    refs: tuple[dict[uuid.UUID, FacilityRef], dict[uuid.UUID, MedicineRef]],
) -> list[StockoutRiskRow]:
    facilities, medicines = refs
    forecasts = forecast_pairs(
        ctx.session,
        ctx.as_of,
        ctx.policy,
        facility_ids=[facility_id] if facility_id else None,
        medicine_ids=[medicine_id] if medicine_id else None,
    )
    rows = [
        stockout.risk_row(f, facilities[fid], medicines[mid])
        for (fid, mid), (_, f) in forecasts.items()
    ]
    rows.sort(
        key=lambda r: risk_sort_key(
            r.risk_level, r.days_until_stockout, r.facility.code, r.medicine.code
        )
    )
    return rows


def _risk_evidence(items: list[StockoutRiskRow], as_of: date) -> list[AssistantEvidence]:
    out: list[AssistantEvidence] = []
    for r in items[:MAX_EVIDENCE_ITEMS]:
        where = f"{r.medicine.name} at {r.facility.name}"
        out.append(
            _ev(
                f"Usable available ({r.medicine.base_unit}): {where}",
                r.usable_available_quantity,
                "inventory_pair",
                r.facility.id,
                as_of,
            )
        )
        out.append(
            _ev(
                f"Risk level: {where}",
                r.risk_level.value,
                "stockout_forecast",
                r.facility.id,
                as_of,
            )
        )
        if r.days_until_stockout is not None:
            out.append(
                _ev(
                    f"Days until stockout: {where}",
                    r.days_until_stockout,
                    "stockout_forecast",
                    r.facility.id,
                    as_of,
                )
            )
    return out


def _forecast_links(items: list[StockoutRiskRow]) -> list[AssistantLink]:
    return [
        _link(
            f"Forecast: {r.medicine.name} at {r.facility.name}",
            f"/forecasts/{r.facility.id}/{r.medicine.id}",
        )
        for r in items[:MAX_EVIDENCE_ITEMS]
    ]


# --- tools -------------------------------------------------------------------------------


def _network_summary(ctx: ToolContext, inp: NetworkSummaryInput) -> ToolResult:
    _require_facility(ctx.session, inp.facility_id)
    refs = load_refs(ctx.session)
    rows = _risk_rows(ctx, inp.facility_id, None, refs)
    counts = risk_counts(r.risk_level for r in rows)
    expiry, _ = expiry_rows(
        ctx.session,
        ctx.as_of,
        ctx.policy,
        *refs,
        facility_ids=[inp.facility_id] if inp.facility_id else None,
    )
    at_risk = [e for e in expiry if e.risk_level in (ExpiryRiskLevel.HIGH, ExpiryRiskLevel.MEDIUM)]
    top = [r for r in rows if r.risk_level in (StockoutRiskLevel.CRITICAL, StockoutRiskLevel.HIGH)]
    top = top[:MAX_EVIDENCE_ITEMS]
    out = {
        "as_of": _d(ctx.as_of),
        "scope": "facility" if inp.facility_id else "network",
        "facilities_monitored": 1 if inp.facility_id else len(refs[0]),
        "pairs_evaluated": len(rows),
        "stockout_risk_counts": counts.model_dump(),
        "expiry_at_risk_batches": len(at_risk),
        "top_risks": [_risk_item(r) for r in top],
        "note": "Counts are of facility-medicine pairs and batches; units are never summed "
        "across medicines.",
    }
    evidence = [
        _ev(f"Pairs at {lv} stockout risk", getattr(counts, lv), "network", None, ctx.as_of)
        for lv in ("critical", "high", "medium")
    ]
    evidence.append(
        _ev("Batches at high or medium expiry risk", len(at_risk), "network", None, ctx.as_of)
    )
    evidence += _risk_evidence(top, ctx.as_of)
    return ToolResult(
        out,
        f"{len(rows)} pairs evaluated; {counts.critical} critical, {counts.high} high.",
        evidence,
        [_link("Overview", "/overview"), *_forecast_links(top)],
    )


def _stockout_risks(ctx: ToolContext, inp: StockoutRisksInput) -> ToolResult:
    _require_facility(ctx.session, inp.facility_id)
    _require_medicine(ctx.session, inp.medicine_id)
    rows = _risk_rows(ctx, inp.facility_id, inp.medicine_id, load_refs(ctx.session))
    counts = risk_counts(r.risk_level for r in rows)
    if inp.risk_level is not None:
        rows = [r for r in rows if r.risk_level is inp.risk_level]
    items = rows[: inp.limit]
    out = {
        "as_of": _d(ctx.as_of),
        "total": len(rows),
        "returned": len(items),
        "stockout_risk_counts": counts.model_dump(),
        "items": [_risk_item(r) for r in items],
    }
    return ToolResult(
        out,
        f"{len(rows)} matching pairs; {len(items)} returned.",
        _risk_evidence(items, ctx.as_of),
        [_link("Stockout risks", "/forecasts"), *_forecast_links(items)],
    )


def _facility_inventory(ctx: ToolContext, inp: FacilityInventoryInput) -> ToolResult:
    _require_facility(ctx.session, inp.facility_id)
    _require_medicine(ctx.session, inp.medicine_id)
    facilities, medicines = load_refs(ctx.session)
    forecasts = forecast_pairs(
        ctx.session,
        ctx.as_of,
        ctx.policy,
        facility_ids=[inp.facility_id],
        medicine_ids=[inp.medicine_id] if inp.medicine_id else None,
    )
    ranked = sorted(
        forecasts.items(),
        key=lambda kv: risk_sort_key(
            kv[1][1].risk_level, kv[1][1].days_until_stockout, "", medicines[kv[0][1]].code
        ),
    )[:MAX_ROWS]
    facility = facilities[inp.facility_id]
    pairs: list[dict[str, Any]] = []
    evidence: list[AssistantEvidence] = []
    for (_, mid), (_, f) in ranked:
        med = medicines[mid]
        q = f.quantities
        pairs.append(
            {
                "medicine": medicine_label(med),
                "medicine_id": str(mid),
                "unit": med.base_unit,
                "on_hand_total": q.on_hand_total,
                "usable_available_quantity": q.usable_available_quantity,
                "reserved_quantity": q.reserved_quantity,
                "blocked_quantity": q.blocked_quantity,
                "expired_quantity": q.expired_quantity,
                "risk_level": f.risk_level.value,
            }
        )
        if len(evidence) < MAX_EVIDENCE_ITEMS:
            evidence.append(
                _ev(
                    f"Usable available ({med.base_unit}): {med.name} at {facility.name}",
                    q.usable_available_quantity,
                    "inventory_pair",
                    inp.facility_id,
                    ctx.as_of,
                )
            )
    batches: list[dict[str, Any]] = []
    if inp.medicine_id is not None:
        rows = ctx.session.scalars(
            select(InventoryBatch)
            .where(
                InventoryBatch.facility_id == inp.facility_id,
                InventoryBatch.medicine_id == inp.medicine_id,
            )
            .order_by(InventoryBatch.expires_on, InventoryBatch.batch_number)
            .limit(MAX_ROWS)
        )
        for b in rows:
            state = BatchState(
                batch_id=str(b.id),
                batch_number=b.batch_number,
                expires_on=b.expires_on,
                on_hand=b.on_hand_quantity,
                reserved=b.reserved_quantity,
                status=BatchStatus(b.status),
                manufactured_on=b.manufactured_on,
            )
            batches.append(
                {
                    "batch_id": str(b.id),
                    "batch_number": b.batch_number,
                    "expires_on": _d(b.expires_on),
                    "days_to_expiry": (b.expires_on - ctx.as_of).days,
                    "on_hand_quantity": b.on_hand_quantity,
                    "reserved_quantity": b.reserved_quantity,
                    "available_quantity": state.available,
                    "status": state.status.value,
                    "is_usable": is_usable(state, ctx.as_of),
                }
            )
    out = {
        "as_of": _d(ctx.as_of),
        "facility": facility.name,
        "facility_id": str(inp.facility_id),
        "pairs": pairs,
        "batches": batches,
    }
    return ToolResult(
        out,
        f"{len(pairs)} medicines at {facility.name}; {len(batches)} batches listed.",
        evidence,
        [_link(facility.name, f"/facilities/{inp.facility_id}"), _link("Inventory", "/inventory")],
    )


def _expiry_risks(ctx: ToolContext, inp: ExpiryRisksInput) -> ToolResult:
    if inp.window_days not in ALLOWED_WINDOWS:
        raise ToolError(f"window_days must be one of {', '.join(map(str, ALLOWED_WINDOWS))}.")
    _require_facility(ctx.session, inp.facility_id)
    _require_medicine(ctx.session, inp.medicine_id)
    rows, _ = expiry_rows(
        ctx.session,
        ctx.as_of,
        ctx.policy,
        *load_refs(ctx.session),
        facility_ids=[inp.facility_id] if inp.facility_id else None,
        medicine_ids=[inp.medicine_id] if inp.medicine_id else None,
        window_days=inp.window_days,
    )
    levels = Counter(r.risk_level.value if r.risk_level else "unassessed" for r in rows)
    items = rows[: inp.limit]
    out = {
        "as_of": _d(ctx.as_of),
        "window_days": inp.window_days,
        "total": len(rows),
        "returned": len(items),
        "risk_counts": dict(levels),
        "items": [
            {
                "batch_id": str(r.batch_id),
                "batch_number": r.batch_number,
                "facility": r.facility.name,
                "facility_id": str(r.facility.id),
                "medicine": medicine_label(r.medicine),
                "medicine_id": str(r.medicine.id),
                "unit": r.medicine.base_unit,
                "expires_on": _d(r.expires_on),
                "days_to_expiry": r.days_to_expiry,
                "available_quantity": r.available_quantity,
                "projected_residual_at_expiry": r.projected_residual_at_expiry,
                "assessment_status": r.assessment_status.value,
                "risk_level": r.risk_level.value if r.risk_level else None,
            }
            for r in items
        ],
    }
    evidence: list[AssistantEvidence] = [
        _ev(
            f"Batches in the {inp.window_days}-day expiry window",
            len(rows),
            "expiry_window",
            None,
            ctx.as_of,
        )
    ]
    for r in items[:MAX_EVIDENCE_ITEMS]:
        where = f"{r.medicine.name} batch {r.batch_number} at {r.facility.name}"
        evidence.append(
            _ev(
                f"Days to expiry: {where}",
                r.days_to_expiry,
                "inventory_batch",
                r.batch_id,
                ctx.as_of,
            )
        )
        if r.projected_residual_at_expiry is not None:
            evidence.append(
                _ev(
                    f"Projected residual at expiry ({r.medicine.base_unit}): {where}",
                    r.projected_residual_at_expiry,
                    "inventory_batch",
                    r.batch_id,
                    ctx.as_of,
                )
            )
    return ToolResult(
        out,
        f"{len(rows)} batches listed in the {inp.window_days}-day window; {len(items)} returned.",
        evidence,
        [_link("Expiry risks", "/expiry")],
    )


def _redistribution(ctx: ToolContext, inp: RedistributionInput) -> ToolResult:
    _require_facility(ctx.session, inp.recipient_facility_id)
    _require_medicine(ctx.session, inp.medicine_id)
    res = redistribution_svc.redistribution_options(
        ctx.session,
        ctx.as_of,
        ctx.policy,
        inp.recipient_facility_id,
        inp.medicine_id,
        inp.horizon_days,
    )
    r = res.recipient
    unit = r.medicine.base_unit
    cands = res.candidates[:MAX_EVIDENCE_ITEMS]
    out = {
        "as_of": _d(ctx.as_of),
        "recipient": r.facility.name,
        "recipient_id": str(r.facility.id),
        "medicine": medicine_label(r.medicine),
        "medicine_id": str(r.medicine.id),
        "unit": unit,
        "recipient_usable_available_quantity": r.usable_available_quantity,
        "recipient_projected_stockout_date": _d(r.projected_stockout_date),
        "recipient_gap": r.recipient_gap,
        "horizon_days": r.horizon_days,
        "candidates_total": len(res.candidates),
        "feasible_candidates": sum(
            1 for c in res.candidates if c.status is CandidateStatus.FEASIBLE
        ),
        "candidates": [
            {
                "donor": c.donor.name,
                "donor_id": str(c.donor.id),
                "status": c.status.value,
                "transfer_quantity": c.transfer_quantity,
                "estimated_transport_days": c.estimated_transport_days,
                "estimated_arrival_date": _d(c.estimated_arrival_date),
                "donor_surplus": c.donor_surplus,
                "units_rescued_from_expiry": c.units_rescued_from_expiry,
                "reason_codes": c.reason_codes,
            }
            for c in cands
        ],
        "reason_codes": res.meta.reason_codes,
    }
    evidence = [
        _ev(
            f"Recipient gap ({unit}): {r.medicine.name} at {r.facility.name}",
            r.recipient_gap,
            "inventory_pair",
            r.facility.id,
            ctx.as_of,
        )
    ]
    for c in cands:
        if c.status is CandidateStatus.FEASIBLE:
            evidence.append(
                _ev(
                    f"Proposed transfer quantity ({unit}) from {c.donor.name}",
                    c.transfer_quantity,
                    "facility",
                    c.donor.id,
                    ctx.as_of,
                )
            )
    return ToolResult(
        out,
        f"{out['feasible_candidates']} feasible donors of {len(res.candidates)} candidates.",
        evidence,
        [
            _link("Redistribution options", "/redistribution"),
            _link(
                f"Forecast: {r.medicine.name} at {r.facility.name}",
                f"/forecasts/{r.facility.id}/{r.medicine.id}",
            ),
        ],
    )


def _strategies(ctx: ToolContext, inp: StrategyInput) -> ToolResult:
    _require_facility(ctx.session, inp.recipient_facility_id)
    _require_medicine(ctx.session, inp.medicine_id)
    res = redistribution_svc.strategy_comparison(
        ctx.session,
        ctx.as_of,
        ctx.policy,
        inp.recipient_facility_id,
        inp.medicine_id,
        inp.horizon_days,
    )
    r = res.recipient
    plans = [
        {
            "code": p.code.value,
            "label": p.label,
            "feasible": p.feasible,
            "total_transfer_units": p.total_transfer_units,
            "donors_used": p.donors_used,
            "latest_arrival_date": _d(p.latest_arrival_date),
            "procurement_suggested_quantity": (
                p.procurement.suggested_quantity if p.procurement else None
            ),
            "projected_unmet_units_after": p.projected_unmet_units_after,
            "expiry_units_rescued": p.expiry_units_rescued,
        }
        for p in res.plans
    ]
    out = {
        "as_of": _d(ctx.as_of),
        "recipient": r.facility.name,
        "medicine": medicine_label(r.medicine),
        "unit": r.medicine.base_unit,
        "recipient_gap": r.recipient_gap,
        "horizon_days": inp.horizon_days,
        "recommended_plan_code": res.recommended_plan_code.value
        if res.recommended_plan_code
        else None,
        "solver": "deterministic_baseline",
        "plans": plans,
    }
    evidence = [
        _ev(
            f"Projected unmet units after plan '{p['label']}'",
            p["projected_unmet_units_after"],
            "strategy_plan",
            r.facility.id,
            ctx.as_of,
        )
        for p in plans
    ]
    return ToolResult(
        out,
        f"{len(plans)} plans compared; recommended: {out['recommended_plan_code']}.",
        evidence,
        [_link("Redistribution strategies", "/redistribution")],
    )


def _procurement_item(r: Any) -> dict[str, Any]:
    return {
        "facility": r.facility.name,
        "facility_id": str(r.facility.id),
        "medicine": medicine_label(r.medicine),
        "medicine_id": str(r.medicine.id),
        "unit": r.medicine.base_unit,
        "recommendation_status": r.recommendation_status.value,
        "usable_available_quantity": r.usable_available_quantity,
        "net_requirement": r.net_requirement,
        "suggested_order_quantity": r.suggested_order_quantity,
        "supplier": r.supplier.name if r.supplier else None,
        "lead_time_days": r.lead_time_days,
        "estimated_arrival_date": _d(r.estimated_arrival_date),
        "projected_stockout_date": _d(r.projected_stockout_date),
        "stockout_before_supplier_arrival": r.stockout_before_supplier_arrival,
        "reason_codes": r.reason_codes,
    }


def _procurement(ctx: ToolContext, inp: ProcurementInput) -> ToolResult:
    _require_facility(ctx.session, inp.facility_id)
    _require_medicine(ctx.session, inp.medicine_id)
    rows, _ = procurement_rows(
        ctx.session,
        ctx.as_of,
        ctx.policy,
        *load_refs(ctx.session),
        facility_ids=[inp.facility_id] if inp.facility_id else None,
        medicine_ids=[inp.medicine_id] if inp.medicine_id else None,
    )
    statuses = Counter(r.recommendation_status.value for r in rows)
    items = rows[: inp.limit]
    out = {
        "as_of": _d(ctx.as_of),
        "total": len(rows),
        "returned": len(items),
        "status_counts": dict(statuses),
        "items": [_procurement_item(r) for r in items],
    }
    evidence: list[AssistantEvidence] = []
    for r in items[:MAX_EVIDENCE_ITEMS]:
        where = f"{r.medicine.name} at {r.facility.name}"
        evidence.append(
            _ev(
                f"Recommendation status: {where}",
                r.recommendation_status.value,
                "procurement_recommendation",
                r.facility.id,
                ctx.as_of,
            )
        )
        if r.suggested_order_quantity is not None:
            evidence.append(
                _ev(
                    f"Suggested order quantity ({r.medicine.base_unit}): {where}",
                    r.suggested_order_quantity,
                    "procurement_recommendation",
                    r.facility.id,
                    ctx.as_of,
                )
            )
    return ToolResult(
        out,
        f"{len(rows)} pairs assessed; {len(items)} returned.",
        evidence,
        [_link("Procurement recommendations", "/procurement")],
    )


def _scenario(ctx: ToolContext, inp: ScenarioInput) -> ToolResult:
    fields_by_type: dict[str, tuple[str, ...]] = {
        "demand_surge": ("facility_id", "medicine_id", "multiplier"),
        "supplier_delay": ("shipment_id", "delay_days"),
        "facility_outage": ("facility_id",),
        "batch_recall": ("batch_id",),
        "route_disruption": ("route_id", "mode", "extra_days"),
    }
    event: dict[str, Any] = {"type": inp.scenario_type}
    for name in fields_by_type[inp.scenario_type]:
        value = getattr(inp, name)
        if value is not None:
            event[name] = str(value) if isinstance(value, uuid.UUID) else value
    try:
        body = sim_sch.ScenarioRunCreate.model_validate(
            {"name": "Assistant what-if", "horizon_days": inp.horizon_days, "events": [event]}
        )
    except ValidationError as exc:
        fields = sorted({".".join(str(p) for p in e["loc"][-1:]) for e in exc.errors()})
        raise ToolError(f"Invalid scenario input (fields: {', '.join(fields)}).") from exc
    try:
        computed = simulations_svc.compute_run(ctx.session, ctx.clock, ctx.policy, body)
    except AppError as exc:
        raise ToolError(exc.message) from exc
    facilities, medicines = load_refs(ctx.session)
    cmp = simulations_svc.comparison_from_results(
        facilities, medicines, ctx.policy, computed.results, computed.as_of
    )
    changed = cmp.changed_pairs[:MAX_ROWS]
    params = [f"{k} {v}" for k, v in event.items() if k != "type" and not str(k).endswith("_id")]
    names = [
        facilities[uuid.UUID(event["facility_id"])].name if "facility_id" in event else "",
        medicines[uuid.UUID(event["medicine_id"])].name if "medicine_id" in event else "",
    ]
    event_summary = " ".join([inp.scenario_type, *params, *(f"[{n}]" for n in names if n)])
    out = {
        "event_summary": event_summary,
        "as_of": _d(computed.as_of),
        "simulation_only": True,
        "persisted": False,
        "scenario_type": inp.scenario_type,
        "horizon_days": inp.horizon_days,
        "pairs_evaluated": cmp.summary.pairs_evaluated,
        "changed_pairs": cmp.summary.changed_pairs,
        "newly_critical_or_high": cmp.summary.newly_critical_or_high,
        "risk_counts_baseline": cmp.risk_counts.baseline.model_dump(),
        "risk_counts_scenario": cmp.risk_counts.scenario.model_dump(),
        "per_medicine": [
            {
                "medicine": medicine_label(p.medicine),
                "unit": p.medicine.base_unit,
                "baseline_unmet_units": p.baseline_unmet_units,
                "scenario_unmet_units": p.scenario_unmet_units,
            }
            for p in cmp.per_medicine[:MAX_ROWS]
        ],
        "changed_pair_items": [
            {
                "facility": c.facility.name,
                "facility_id": str(c.facility.id),
                "medicine": medicine_label(c.medicine),
                "medicine_id": str(c.medicine.id),
                "baseline_risk": c.baseline_risk.value,
                "scenario_risk": c.scenario_risk.value,
                "baseline_stockout_date": _d(c.baseline_stockout_date),
                "scenario_stockout_date": _d(c.scenario_stockout_date),
            }
            for c in changed
        ],
        "label": sim_sch.SIMULATION_LABEL,
    }
    evidence = [
        _ev(
            "Pairs whose risk changes in the scenario",
            cmp.summary.changed_pairs,
            "scenario",
            None,
            computed.as_of,
        ),
        _ev(
            "Pairs newly critical or high in the scenario",
            cmp.summary.newly_critical_or_high,
            "scenario",
            None,
            computed.as_of,
        ),
    ]
    return ToolResult(
        out,
        f"Simulation only: {cmp.summary.changed_pairs} of {cmp.summary.pairs_evaluated} "
        "pairs change.",
        evidence,
        [_link("Crisis Lab simulations", "/simulations")],
    )


def _explain(ctx: ToolContext, inp: ExplainInput) -> ToolResult:
    _require_facility(ctx.session, inp.facility_id)
    _require_medicine(ctx.session, inp.medicine_id)
    facilities, medicines = load_refs(ctx.session)
    f_ref, m_ref = facilities[inp.facility_id], medicines[inp.medicine_id]
    forecasts = forecast_pairs(
        ctx.session,
        ctx.as_of,
        ctx.policy,
        facility_ids=[inp.facility_id],
        medicine_ids=[inp.medicine_id],
    )
    pair = forecasts.get((inp.facility_id, inp.medicine_id))
    out: dict[str, Any] = {
        "as_of": _d(ctx.as_of),
        "facility": f_ref.name,
        "facility_id": str(f_ref.id),
        "medicine": medicine_label(m_ref),
        "medicine_id": str(m_ref.id),
        "unit": m_ref.base_unit,
        "explanation": None,
        "risk_level": None,
        "top_redistribution": None,
        "procurement": None,
    }
    evidence: list[AssistantEvidence] = []
    links = [_link(f"Forecast: {m_ref.name} at {f_ref.name}", f"/forecasts/{f_ref.id}/{m_ref.id}")]
    if pair is None:
        out["explanation"] = (
            "No inventory or consumption data exists for this facility and medicine."
        )
        return ToolResult(out, "No data for this pair.", evidence, links)
    forecast = pair[1]
    out["explanation"] = stockout.explanation(forecast, f_ref, m_ref)
    out["risk_level"] = forecast.risk_level.value
    out["days_until_stockout"] = forecast.days_until_stockout
    out["projected_stockout_date"] = _d(forecast.projected_stockout_date)
    out["usable_available_quantity"] = forecast.quantities.usable_available_quantity
    row = stockout.risk_row(forecast, f_ref, m_ref)
    evidence += _risk_evidence([row], ctx.as_of)
    redist = redistribution_svc.redistribution_options(
        ctx.session, ctx.as_of, ctx.policy, inp.facility_id, inp.medicine_id, None
    )
    top = next((c for c in redist.candidates if c.status is CandidateStatus.FEASIBLE), None)
    if top is not None:
        out["top_redistribution"] = {
            "donor": top.donor.name,
            "donor_id": str(top.donor.id),
            "transfer_quantity": top.transfer_quantity,
            "estimated_arrival_date": _d(top.estimated_arrival_date),
        }
        evidence.append(
            _ev(
                f"Top donor transfer quantity ({m_ref.base_unit}) from {top.donor.name}",
                top.transfer_quantity,
                "facility",
                top.donor.id,
                ctx.as_of,
            )
        )
        links.append(_link("Redistribution options", "/redistribution"))
    prows, _ = procurement_rows(
        ctx.session,
        ctx.as_of,
        ctx.policy,
        facilities,
        medicines,
        facility_ids=[inp.facility_id],
        medicine_ids=[inp.medicine_id],
    )
    if prows:
        out["procurement"] = _procurement_item(prows[0])
        links.append(_link("Procurement recommendations", "/procurement"))
    return ToolResult(out, f"Explained {m_ref.name} at {f_ref.name}.", evidence, links)


# --- registry ----------------------------------------------------------------------------


def _schema(props: dict[str, dict[str, Any]], required: list[str]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": props,
        "required": required,
        "additionalProperties": False,
    }


_UUID = "string"
_FAC = {
    "type": _UUID,
    "description": "Facility UUID taken from the context or a prior tool result.",
}
_MED = {
    "type": _UUID,
    "description": "Medicine UUID taken from the context or a prior tool result.",
}
_LIMIT = {"type": "integer", "description": "Maximum rows to return (1-10)."}


@dataclass(frozen=True, slots=True)
class ToolSpec:
    name: str
    description: str
    model: type[ToolInput]
    schema: dict[str, Any]
    handler: Callable[[ToolContext, Any], ToolResult]


TOOLS: dict[str, ToolSpec] = {
    spec.name: spec
    for spec in (
        ToolSpec(
            "get_network_summary",
            "Network-wide (or one facility) counts of stockout risk by level and expiry-risk "
            "batches, plus the top critical/high pairs. Read-only.",
            NetworkSummaryInput,
            _schema({"facility_id": _FAC}, []),
            _network_summary,
        ),
        ToolSpec(
            "get_stockout_risks",
            "List facility-medicine pairs by stockout risk (critical first) with usable stock, "
            "days of cover and projected stockout date. Read-only.",
            StockoutRisksInput,
            _schema(
                {
                    "facility_id": _FAC,
                    "medicine_id": _MED,
                    "risk_level": {
                        "type": "string",
                        "enum": [lv.value for lv in StockoutRiskLevel],
                    },
                    "limit": _LIMIT,
                },
                [],
            ),
            _stockout_risks,
        ),
        ToolSpec(
            "get_facility_inventory",
            "Usable, reserved, blocked and expired quantities per medicine at one facility, and "
            "batch detail when a medicine is given. Read-only.",
            FacilityInventoryInput,
            _schema({"facility_id": _FAC, "medicine_id": _MED}, ["facility_id"]),
            _facility_inventory,
        ),
        ToolSpec(
            "get_expiry_risks",
            "Batches ordered by projected expiry residual risk, within a window of 7, 30, 60 or "
            "90 days. Read-only.",
            ExpiryRisksInput,
            _schema(
                {
                    "facility_id": _FAC,
                    "medicine_id": _MED,
                    "window_days": {"type": "integer", "enum": list(ALLOWED_WINDOWS)},
                    "limit": _LIMIT,
                },
                [],
            ),
            _expiry_risks,
        ),
        ToolSpec(
            "find_redistribution_options",
            "Donor facilities that could transfer a medicine to a recipient, with feasible "
            "quantities and arrival dates. Never creates a proposal.",
            RedistributionInput,
            _schema(
                {
                    "recipient_facility_id": _FAC,
                    "medicine_id": _MED,
                    "horizon_days": {"type": "integer", "description": "Planning horizon 7-90."},
                },
                ["recipient_facility_id", "medicine_id"],
            ),
            _redistribution,
        ),
        ToolSpec(
            "compare_supply_strategies",
            "Compare deterministic supply plans (transfer, procurement, combined) for a "
            "recipient and medicine. Read-only; creates nothing.",
            StrategyInput,
            _schema(
                {
                    "recipient_facility_id": _FAC,
                    "medicine_id": _MED,
                    "horizon_days": {"type": "integer", "description": "Planning horizon 7-90."},
                },
                ["recipient_facility_id", "medicine_id"],
            ),
            _strategies,
        ),
        ToolSpec(
            "get_procurement_plan",
            "Procurement recommendations (order status, suggested quantity, supplier, arrival) "
            "for pairs in scope. Never creates an order.",
            ProcurementInput,
            _schema({"facility_id": _FAC, "medicine_id": _MED, "limit": _LIMIT}, []),
            _procurement,
        ),
        ToolSpec(
            "run_scenario_simulation",
            "Evaluate ONE what-if event on an in-memory snapshot (simulation only, nothing is "
            "saved). Provide scenario_type and the fields it needs: demand_surge needs "
            "facility_id, medicine_id, multiplier (1.1-5); facility_outage needs facility_id; "
            "supplier_delay needs shipment_id, delay_days; batch_recall needs batch_id; "
            "route_disruption needs route_id, mode and extra_days for delay.",
            ScenarioInput,
            _schema(
                {
                    "scenario_type": {
                        "type": "string",
                        "enum": [
                            "demand_surge",
                            "supplier_delay",
                            "facility_outage",
                            "batch_recall",
                            "route_disruption",
                        ],
                    },
                    "facility_id": _FAC,
                    "medicine_id": _MED,
                    "multiplier": {"type": "number"},
                    "shipment_id": {"type": _UUID},
                    "delay_days": {"type": "integer"},
                    "batch_id": {"type": _UUID},
                    "route_id": {"type": _UUID},
                    "mode": {"type": "string", "enum": ["unavailable", "delay"]},
                    "extra_days": {"type": "integer"},
                    "horizon_days": {"type": "integer", "description": "Horizon 7-90."},
                },
                ["scenario_type"],
            ),
            _scenario,
        ),
        ToolSpec(
            "explain_recommendation",
            "Deterministic explanation of the stockout forecast for a facility and medicine, "
            "plus the top redistribution candidate and the procurement suggestion. Read-only.",
            ExplainInput,
            _schema({"facility_id": _FAC, "medicine_id": _MED}, ["facility_id", "medicine_id"]),
            _explain,
        ),
    )
}


def tool_definitions() -> list[dict[str, Any]]:
    """Provider-facing tool definitions (strict, no additional properties)."""
    return [
        {
            "name": t.name,
            "description": t.description,
            "input_schema": t.schema,
            "strict": True,
        }
        for t in TOOLS.values()
    ]


def _error(message: str) -> ToolResult:
    return ToolResult({"error": message}, f"Error: {message}", is_error=True)


def execute_tool(ctx: ToolContext, name: str, raw_input: Any) -> ToolResult:
    """Run an allowlisted tool. Unknown names, bad input and failures become error results."""
    spec = TOOLS.get(name)
    if spec is None:
        return _error(f"Tool '{name}' is not available. This assistant is read-only.")
    if not isinstance(raw_input, dict):
        return _error("Tool input must be a JSON object.")
    try:
        parsed = spec.model.model_validate(raw_input)
    except ValidationError as exc:
        fields = sorted({".".join(str(p) for p in e["loc"]) or "input" for e in exc.errors()})
        return _error(f"Invalid input (fields: {', '.join(fields)}).")
    try:
        return spec.handler(ctx, parsed)
    except ToolError as exc:
        return _error(str(exc))
    except AppError as exc:
        return _error(exc.message)
    except Exception:  # a tool failure must never crash the chat
        logger.exception("assistant tool %s failed", name)
        return _error("The tool failed unexpectedly.")
