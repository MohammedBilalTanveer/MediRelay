"""Procurement proposal read-side queries and response presentation."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.enums import CreatedSource, ProcurementStatus
from app.core.errors import NotFoundError
from app.models import AuditLog, IncomingShipment, ProcurementProposal, Supplier
from app.schemas.procurement import ProcurementRecommendationOut, SupplierRef
from app.schemas.refs import FacilityRef, MedicineRef
from app.schemas.workflow import ProcurementProposalOut
from app.services.audit import audit_entry
from app.services.procurement_workflow.common import ENTITY


def output(
    session: Session,
    proposal: ProcurementProposal,
    facilities: Mapping[uuid.UUID, FacilityRef],
    medicines: Mapping[uuid.UUID, MedicineRef],
    *,
    with_history: bool,
) -> ProcurementProposalOut:
    supplier: SupplierRef | None = None
    if proposal.supplier_id is not None:
        supplier_row = session.get(Supplier, proposal.supplier_id)
        if supplier_row is not None:
            supplier = SupplierRef(
                id=supplier_row.id,
                code=supplier_row.code,
                name=supplier_row.name,
            )
    shipment_id = session.scalar(
        select(IncomingShipment.id).where(IncomingShipment.procurement_proposal_id == proposal.id)
    )
    history: list[AuditLog] = (
        list(
            session.scalars(
                select(AuditLog)
                .where(
                    AuditLog.entity_type == ENTITY,
                    AuditLog.entity_id == proposal.id,
                )
                .order_by(AuditLog.created_at, AuditLog.id)
            )
        )
        if with_history
        else []
    )
    evidence: ProcurementRecommendationOut | dict[str, Any]
    try:
        evidence = ProcurementRecommendationOut.model_validate(proposal.evidence)
    except ValueError:
        evidence = proposal.evidence
    return ProcurementProposalOut(
        id=proposal.id,
        proposal_code=proposal.proposal_code,
        facility=facilities[proposal.facility_id],
        medicine=medicines[proposal.medicine_id],
        status=ProcurementStatus(proposal.status),
        requested_quantity=proposal.requested_quantity,
        recommended_quantity=proposal.recommended_quantity,
        supplier=supplier,
        estimated_lead_time_days=proposal.estimated_lead_time_days,
        reason_summary=proposal.reason_summary,
        evidence=evidence,
        shipment_id=shipment_id,
        created_source=CreatedSource(proposal.created_source),
        created_at=proposal.created_at,
        created_by_user_id=proposal.created_by_user_id,
        reviewed_by_label=proposal.reviewed_by_label,
        reviewed_by_user_id=proposal.reviewed_by_user_id,
        reviewed_at=proposal.reviewed_at,
        ordered_by_user_id=proposal.ordered_by_user_id,
        received_by_user_id=proposal.received_by_user_id,
        status_reason=proposal.status_reason,
        history=[audit_entry(entry) for entry in history],
    )


def proposal_detail(
    session: Session,
    proposal_id: uuid.UUID,
    facilities: Mapping[uuid.UUID, FacilityRef],
    medicines: Mapping[uuid.UUID, MedicineRef],
) -> ProcurementProposalOut:
    proposal = session.get(
        ProcurementProposal,
        proposal_id,
        populate_existing=True,
    )
    if proposal is None:
        raise NotFoundError("Procurement proposal not found.")
    return output(
        session,
        proposal,
        facilities,
        medicines,
        with_history=True,
    )


def proposal_rows(
    session: Session,
    proposals: list[ProcurementProposal],
    facilities: Mapping[uuid.UUID, FacilityRef],
    medicines: Mapping[uuid.UUID, MedicineRef],
) -> list[ProcurementProposalOut]:
    return [
        output(
            session,
            proposal,
            facilities,
            medicines,
            with_history=True,
        )
        for proposal in proposals
    ]
