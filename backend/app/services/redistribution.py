"""Redistribution options (R1-R8): repository inputs -> pure engine -> API shapes."""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.enums import (
    AlgorithmVersion,
    BatchStatus,
    FacilityStatus,
    RouteStatus,
    StorageRequirement,
)
from app.algorithms.inventory import is_expired, is_usable
from app.algorithms.redistribution import (
    DonorCandidate,
    DonorInput,
    FacilityInfo,
    MedicineInfo,
    PairData,
    RecipientInput,
    RouteInfo,
    find_recipient_options,
    find_redistribution_options,
)
from app.algorithms.strategy import StrategyPlan, compare_strategies
from app.algorithms.types import BatchState, DomainWarning, Policy
from app.core.errors import NotFoundError
from app.models import Facility, InventoryBatch, Medicine, Supplier, TransportRoute
from app.repositories.analytics_inputs import PairInputs, load_pair_inputs
from app.schemas.inventory import BatchRow
from app.schemas.procurement import SupplierRef
from app.schemas.redistribution import (
    CandidateBatch,
    DonorCandidateOut,
    RecipientCandidateOut,
    RecipientOptions,
    RecipientSummaryOut,
    RedistributionOptions,
    StrategyBatchOut,
    StrategyComparison,
    StrategyPlanOut,
    StrategyProcurementOut,
    StrategySolver,
    StrategyTransferOut,
)
from app.schemas.refs import AnalyticsMeta, WarningItem
from app.services.forecasting import analytics_meta
from app.services.refs import facility_ref, medicine_ref
from app.services.stockout import dp2_opt

ASSUMPTIONS: tuple[str, ...] = (
    "Medicines are matched by identical medicine record only; no substitution is inferred (M1-M2).",
    "Donor protected quantity covers its own demand over lead time plus safety buffer (Q6).",
    "Quantities are limited by what the recipient can consume before the batch expiry buffer.",
    "Only confirmed inbound is counted; approved, proposed and planned inbound is not (Q9-Q11).",
)


def _facility_info(f: Facility) -> FacilityInfo:
    return FacilityInfo(
        facility_id=str(f.id),
        code=f.code,
        status=FacilityStatus(f.status),
        has_cold_chain_storage=f.has_cold_chain_storage,
    )


def _route_info(r: TransportRoute | None) -> RouteInfo | None:
    if r is None:
        return None
    return RouteInfo(
        route_id=str(r.id),
        transit_days=r.transit_days,
        cold_chain_capable=r.cold_chain_capable,
        status=RouteStatus(r.status),
    )


def _medicine_info(m: Medicine) -> MedicineInfo:
    verified = all(v and v.strip() for v in (m.strength, m.dosage_form, m.route, m.base_unit))
    return MedicineInfo(
        medicine_id=str(m.id),
        storage_requirement=StorageRequirement(m.storage_requirement),
        presentation_verified=bool(verified),
    )


def _pair_data(pair: PairInputs | None) -> PairData:
    if pair is None:
        return PairData()
    return PairData(
        batches=pair.batches,
        consumption=pair.consumption,
        inbound=pair.inbound,
        supplier_options=pair.supplier_options,
    )


def _meta(
    as_of: date,
    policy: Policy,
    warnings: list[DomainWarning],
    reasons: list[str],
    limitations: list[str],
) -> AnalyticsMeta:
    base = analytics_meta(as_of, AlgorithmVersion.REDISTRIBUTION, policy, warnings=warnings)
    return base.model_copy(
        update={
            "assumptions": [*base.assumptions, *ASSUMPTIONS],
            "limitations": [*base.limitations, *limitations],
            "reason_codes": list(dict.fromkeys(reasons)),
        }
    )


def _candidate_out(c: DonorCandidate, facilities: dict[str, Facility]) -> DonorCandidateOut:
    return DonorCandidateOut(
        donor=facility_ref(facilities[c.donor.facility_id]),
        status=c.status,
        is_preventive=c.is_preventive,
        transfer_quantity=c.transfer_quantity,
        route_id=uuid.UUID(c.route.route_id) if c.route is not None else None,
        estimated_transport_days=c.estimated_transport_days,
        estimated_arrival_date=c.estimated_arrival_date,
        batches=[
            CandidateBatch(
                batch_id=uuid.UUID(b.batch_id),
                batch_number=b.batch_number,
                expires_on=b.expires_on,
                available_quantity=b.available_quantity,
                absorbable_units=b.absorbable_units,
                quantity=b.quantity,
            )
            for b in c.batches
        ],
        donor_usable_available_before=c.donor_usable_available_before,
        donor_protected_quantity=c.donor_protected_quantity,
        donor_surplus=c.donor_surplus,
        donor_usable_available_after=c.donor_usable_available_after,
        units_rescued_from_expiry=c.units_rescued_from_expiry,
        reason_codes=[str(r) for r in c.reason_codes],
        warnings=[WarningItem(code=w.code, message=w.message) for w in c.warnings],
    )


def _load_donor_universe(
    session: Session, as_of: date, recipient_id: uuid.UUID, medicine_id: uuid.UUID
) -> tuple[dict[str, Facility], PairData, list[DonorInput]]:
    """Facilities by id, the recipient's pair data and the R3 donor universe."""
    facilities = {str(f.id): f for f in session.scalars(select(Facility))}
    inputs = load_pair_inputs(session, as_of, medicine_ids=[medicine_id])
    routes = {
        r.from_facility_id: r
        for r in session.scalars(
            select(TransportRoute).where(TransportRoute.to_facility_id == recipient_id)
        )
    }
    donors = [  # R3: every other facility holding at least one batch, in any status
        DonorInput(
            _facility_info(facilities[str(fid)]),
            _route_info(routes.get(fid)),
            _pair_data(pair),
        )
        for (fid, _), pair in inputs.items()
        if fid != recipient_id and pair.batches
    ]
    return facilities, _pair_data(inputs.get((recipient_id, medicine_id))), donors


def redistribution_options(
    session: Session,
    as_of: date,
    policy: Policy,
    recipient_id: uuid.UUID,
    medicine_id: uuid.UUID,
    horizon_days: int | None,
) -> RedistributionOptions:
    recipient = session.get(Facility, recipient_id)
    medicine = session.get(Medicine, medicine_id)
    if recipient is None or medicine is None:
        raise NotFoundError("Facility or medicine not found.")

    facilities, recipient_data, donors = _load_donor_universe(
        session, as_of, recipient_id, medicine_id
    )
    result = find_redistribution_options(
        as_of=as_of,
        recipient=_facility_info(recipient),
        recipient_data=recipient_data,
        medicine=_medicine_info(medicine),
        donors=donors,
        policy=policy,
        horizon_days=horizon_days,
    )
    warnings = list(result.warnings)
    for c in result.candidates:
        warnings.extend(c.warnings)
    limitations: list[str] = []
    if result.recipient.data_quality_status.value != "sufficient":
        limitations.append(
            "Recipient demand data quality is "
            f"{result.recipient.data_quality_status.value}; treat the gap as indicative."
        )
    r = result.recipient
    return RedistributionOptions(
        meta=_meta(as_of, policy, warnings, [str(c) for c in result.reason_codes], limitations),
        recipient=RecipientSummaryOut(
            facility=facility_ref(recipient),
            medicine=medicine_ref(medicine),
            usable_available_quantity=r.usable_available_quantity,
            adjusted_adc=dp2_opt(r.adjusted_adc),
            projected_stockout_date=r.projected_stockout_date,
            recipient_gap=r.recipient_gap,
            horizon_days=r.horizon_days,
        ),
        candidates=[_candidate_out(c, facilities) for c in result.candidates],
    )


def _batch_row(b: InventoryBatch, f: Facility, m: Medicine, as_of: date) -> BatchRow:
    state = BatchState(
        batch_id=str(b.id),
        batch_number=b.batch_number,
        expires_on=b.expires_on,
        on_hand=b.on_hand_quantity,
        reserved=b.reserved_quantity,
        status=BatchStatus(b.status),
        manufactured_on=b.manufactured_on,
    )
    return BatchRow(
        id=b.id,
        facility=facility_ref(f),
        medicine=medicine_ref(m),
        batch_number=b.batch_number,
        manufactured_on=b.manufactured_on,
        expires_on=b.expires_on,
        days_to_expiry=(b.expires_on - as_of).days,
        on_hand_quantity=b.on_hand_quantity,
        reserved_quantity=b.reserved_quantity,
        available_quantity=state.available,
        status=state.status,
        is_usable=is_usable(state, as_of),
        is_expired=is_expired(b.expires_on, as_of),
        storage_condition_status=b.storage_condition_status,
        source_reference=b.source_reference,
    )


def recipient_options(
    session: Session,
    as_of: date,
    policy: Policy,
    batch_id: uuid.UUID,
    horizon_days: int | None,
) -> RecipientOptions:
    found = session.execute(
        select(InventoryBatch, Facility, Medicine)
        .join(Facility, Facility.id == InventoryBatch.facility_id)
        .join(Medicine, Medicine.id == InventoryBatch.medicine_id)
        .where(InventoryBatch.id == batch_id)
    ).one_or_none()
    if found is None:
        raise NotFoundError("Batch not found.")
    batch, donor, medicine = found

    facilities = {f.id: f for f in session.scalars(select(Facility))}
    inputs = load_pair_inputs(session, as_of, medicine_ids=[medicine.id])
    routes = {
        r.to_facility_id: r
        for r in session.scalars(
            select(TransportRoute).where(TransportRoute.from_facility_id == donor.id)
        )
    }
    recipients = [  # R8: every other facility is evaluated, including those with no data
        RecipientInput(
            _facility_info(f),
            _route_info(routes.get(f.id)),
            _pair_data(inputs.get((f.id, medicine.id))),
        )
        for f in facilities.values()
        if f.id != donor.id
    ]
    result = find_recipient_options(
        as_of=as_of,
        donor=_facility_info(donor),
        donor_data=_pair_data(inputs.get((donor.id, medicine.id))),
        batch_id=str(batch.id),
        medicine=_medicine_info(medicine),
        recipients=recipients,
        policy=policy,
        horizon_days=horizon_days,
    )
    by_id = {str(f.id): f for f in facilities.values()}
    warnings = list(result.warnings)
    reasons: list[str] = []
    for c in result.candidates:
        warnings.extend(c.warnings)
        reasons.extend(str(r) for r in c.reason_codes)
    return RecipientOptions(
        meta=_meta(as_of, policy, warnings, reasons, []),
        batch=_batch_row(batch, donor, medicine, as_of),
        candidates=[
            RecipientCandidateOut(
                recipient=facility_ref(by_id[c.recipient.facility_id]),
                status=c.status,
                is_preventive=c.is_preventive,
                transfer_quantity=c.transfer_quantity,
                estimated_arrival_date=c.estimated_arrival_date,
                absorbable_units=c.absorbable_units,
                recipient_gap=c.recipient_gap,
                reason_codes=[str(r) for r in c.reason_codes],
            )
            for c in result.candidates
        ],
    )


STRATEGY_ASSUMPTIONS: tuple[str, ...] = (
    "Plans are a deterministic baseline comparison, not a mathematical optimum (ST3).",
    "Multi-donor plans add donors greedily in R7 order; each donor is used at most once and "
    "earlier transfers count as confirmed inbound at their arrival dates (ST1).",
    "Procurement assumes an order placed on the business date (PR10); with an unknown lead time "
    "no arrival date exists, so the order is not counted in the projected unmet units.",
    "No cost data exists; plans are compared on unmet units, procurement units, donors and timing.",
)


def _strategy_plan_out(
    plan: StrategyPlan,
    facilities: dict[str, Facility],
    suppliers: dict[str, tuple[str, str]],
) -> StrategyPlanOut:
    procurement = None
    if plan.procurement is not None:
        option = plan.procurement.supplier
        supplier = None
        if option is not None:
            code, name = suppliers.get(option.supplier_id, (option.supplier_code, ""))
            supplier = SupplierRef(id=uuid.UUID(option.supplier_id), code=code, name=name)
        procurement = StrategyProcurementOut(
            raw_quantity=plan.procurement.raw_quantity,
            suggested_quantity=plan.procurement.suggested_quantity,
            supplier=supplier,
            estimated_arrival_date=plan.procurement.estimated_arrival_date,
        )
    return StrategyPlanOut(
        code=plan.code,
        label=plan.label,
        feasible=plan.feasible,
        transfers=[
            StrategyTransferOut(
                donor=facility_ref(facilities[t.donor.facility_id]),
                quantity=t.quantity,
                estimated_arrival_date=t.estimated_arrival_date,
                batches=[
                    StrategyBatchOut(
                        batch_id=uuid.UUID(b.batch_id),
                        batch_number=b.batch_number,
                        quantity=b.quantity,
                    )
                    for b in t.batches
                ],
            )
            for t in plan.transfers
        ],
        total_transfer_units=plan.total_transfer_units,
        donors_used=plan.donors_used,
        latest_arrival_date=plan.latest_arrival_date,
        procurement=procurement,
        projected_unmet_units_after=plan.projected_unmet_units_after,
        expiry_units_rescued=plan.expiry_units_rescued,
        is_preventive=plan.is_preventive,
        reason_codes=[str(c) for c in plan.reason_codes],
    )


def strategy_comparison(
    session: Session,
    as_of: date,
    policy: Policy,
    recipient_id: uuid.UUID,
    medicine_id: uuid.UUID,
    horizon_days: int,
) -> StrategyComparison:
    """Read-only ST1-ST3 comparison; writes nothing and creates no proposals."""
    recipient = session.get(Facility, recipient_id)
    medicine = session.get(Medicine, medicine_id)
    if recipient is None or medicine is None:
        raise NotFoundError("Facility or medicine not found.")

    facilities, recipient_data, donors = _load_donor_universe(
        session, as_of, recipient_id, medicine_id
    )
    suppliers = {str(s.id): (s.code, s.name) for s in session.scalars(select(Supplier))}
    result = compare_strategies(
        as_of=as_of,
        recipient=_facility_info(recipient),
        recipient_data=recipient_data,
        medicine=_medicine_info(medicine),
        donors=donors,
        policy=policy,
        horizon_days=horizon_days,
    )
    base = analytics_meta(as_of, AlgorithmVersion.STRATEGY, policy, warnings=result.warnings)
    meta = base.model_copy(
        update={
            "assumptions": [*base.assumptions, *ASSUMPTIONS, *STRATEGY_ASSUMPTIONS],
            "reason_codes": list(dict.fromkeys(str(c) for c in result.reason_codes)),
        }
    )
    r = result.recipient
    return StrategyComparison(
        meta=meta,
        recipient=RecipientSummaryOut(
            facility=facility_ref(recipient),
            medicine=medicine_ref(medicine),
            usable_available_quantity=r.usable_available_quantity,
            adjusted_adc=dp2_opt(r.adjusted_adc),
            projected_stockout_date=r.projected_stockout_date,
            recipient_gap=r.recipient_gap,
            horizon_days=r.horizon_days,
        ),
        plans=[_strategy_plan_out(p, facilities, suppliers) for p in result.plans],
        recommended_plan_code=result.recommended_plan_code,
        solver=StrategySolver(),
    )
