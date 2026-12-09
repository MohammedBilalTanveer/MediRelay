"""Procurement proposal creation and validation."""

from __future__ import annotations

import uuid
from collections.abc import Mapping

from sqlalchemy.orm import Session

from app.algorithms.enums import (
    AlgorithmVersion,
    CreatedSource,
    ProcurementStatus,
    ReasonCode,
)
from app.algorithms.types import Policy
from app.core.actors import ActorContext
from app.core.clock import Clock
from app.core.errors import BusinessValidationError, NotFoundError
from app.models import ProcurementProposal, Supplier
from app.repositories.analytics_inputs import load_pair_inputs
from app.schemas.procurement import SupplierRef
from app.schemas.refs import FacilityRef, MedicineRef, WarningItem
from app.schemas.workflow import ProcurementCreate
from app.services.audit import write_audit
from app.services.locking import write_transaction
from app.services.procurement import procurement_rows
from app.services.procurement_workflow.common import ENTITY, next_code, supplier_option


def create_proposal(
    session: Session,
    clock: Clock,
    policy: Policy,
    body: ProcurementCreate,
    facilities: Mapping[uuid.UUID, FacilityRef],
    medicines: Mapping[uuid.UUID, MedicineRef],
    actor: ActorContext,
) -> uuid.UUID:
    as_of = clock.today()
    if body.facility_id not in facilities or body.medicine_id not in medicines:
        raise NotFoundError("Facility or medicine not found.")
    with write_transaction(session, policy):
        rows, _ = procurement_rows(
            session,
            as_of,
            policy,
            dict(facilities),
            dict(medicines),
            facility_ids=[body.facility_id],
            medicine_ids=[body.medicine_id],
        )
        if not rows:
            raise BusinessValidationError(
                "No inventory or demand data exists for this facility and medicine.",
                details={
                    "reason_codes": [ReasonCode.DATA_INSUFFICIENT.value],
                    "failed_checks": [
                        {
                            "check": "pair_data",
                            "reason_code": ReasonCode.DATA_INSUFFICIENT.value,
                            "detail": "No batches or consumption records for this pair.",
                        }
                    ],
                },
            )
        recommendation = rows[0]
        supplier: SupplierRef | None = recommendation.supplier
        lead_time = recommendation.lead_time_days if recommendation.supplier is not None else None
        if body.supplier_id is not None:
            supplier_row = session.get(Supplier, body.supplier_id)
            if supplier_row is None:
                raise NotFoundError("Supplier not found.")
            inputs = load_pair_inputs(
                session,
                as_of,
                facility_ids=[body.facility_id],
                medicine_ids=[body.medicine_id],
            )
            pair = inputs.get((body.facility_id, body.medicine_id))
            option = supplier_option(
                pair.supplier_options if pair else (),
                supplier_row.id,
                as_of,
            )
            if option is None:
                raise BusinessValidationError(
                    "The supplier has no active lead-time option for this facility and medicine.",
                    details={
                        "reason_codes": [ReasonCode.LEAD_TIME_UNKNOWN.value],
                        "failed_checks": [
                            {
                                "check": "supplier_option",
                                "reason_code": ReasonCode.LEAD_TIME_UNKNOWN.value,
                                "detail": (
                                    f"Supplier {supplier_row.code} has no valid lead time (L1)."
                                ),
                            }
                        ],
                    },
                )
            supplier = SupplierRef(
                id=supplier_row.id,
                code=supplier_row.code,
                name=supplier_row.name,
            )
            lead_time = option.lead_time_days
        evidence = recommendation
        if (
            recommendation.suggested_order_quantity is not None
            and body.quantity != recommendation.suggested_order_quantity
        ):
            evidence = recommendation.model_copy(
                update={
                    "warnings": [
                        *recommendation.warnings,
                        WarningItem(
                            code=ReasonCode.QUANTITY_DIFFERS_FROM_RECOMMENDATION.value,
                            message=(
                                f"Requested {body.quantity} differs from the suggested "
                                f"{recommendation.suggested_order_quantity}."
                            ),
                        ),
                    ]
                }
            )
        medicine = medicines[body.medicine_id]
        facility = facilities[body.facility_id]
        suggested = (
            "n/a"
            if recommendation.suggested_order_quantity is None
            else str(recommendation.suggested_order_quantity)
        )
        summary = (
            f"Request {body.quantity} {medicine.base_unit} of {medicine.name} "
            f"for {facility.name}. Engine status: "
            f"{recommendation.recommendation_status.value}; suggested {suggested}."
        )
        if body.justification:
            summary += f" Justification: {body.justification}"
        proposal_id = uuid.uuid4()
        proposal = ProcurementProposal(
            id=proposal_id,
            proposal_code=next_code(session, as_of.year),
            facility_id=body.facility_id,
            medicine_id=body.medicine_id,
            requested_quantity=body.quantity,
            recommended_quantity=recommendation.suggested_order_quantity,
            supplier_id=supplier.id if supplier else None,
            estimated_lead_time_days=lead_time,
            status=ProcurementStatus.PROPOSED.value,
            reason_summary=summary,
            evidence=evidence.model_dump(mode="json"),
            algorithm_version=AlgorithmVersion.PROCUREMENT.value,
            created_source=CreatedSource.DEMO_UI.value,
            created_by_user_id=actor.user_id,
        )
        session.add(proposal)
        write_audit(
            session,
            clock,
            action="PROCUREMENT_PROPOSED",
            entity_type=ENTITY,
            entity_id=proposal_id,
            before=None,
            after={
                "status": "proposed",
                "proposal_code": proposal.proposal_code,
                "requested_quantity": body.quantity,
                "recommended_quantity": recommendation.suggested_order_quantity,
            },
            reason=body.justification or None,
            actor=actor,
            scope_facility_ids={body.facility_id},
        )
    return proposal_id
