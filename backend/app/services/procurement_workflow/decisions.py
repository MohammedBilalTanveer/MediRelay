"""Procurement proposal approve, reject and cancel commands."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.algorithms.enums import ProcurementStatus
from app.algorithms.types import Policy
from app.core.actors import ActorContext, require_independent_reviewer
from app.core.clock import Clock
from app.services.audit import write_audit
from app.services.locking import write_transaction
from app.services.procurement_workflow.common import ENTITY, lock, require, state


def simple(
    session: Session,
    clock: Clock,
    policy: Policy,
    proposal_id: uuid.UUID,
    *,
    allowed: tuple[ProcurementStatus, ...],
    target: ProcurementStatus,
    action: str,
    audit_action: str,
    reason: str | None,
    review: bool,
    actor: ActorContext,
) -> None:
    with write_transaction(session, policy):
        proposal = lock(session, proposal_id)
        require(proposal, allowed, action)
        if review:
            require_independent_reviewer(
                proposal.created_by_user_id,
                actor,
                "procurement request",
            )
        before = state(proposal)
        proposal.status = target.value
        if reason and target in (
            ProcurementStatus.REJECTED,
            ProcurementStatus.CANCELLED,
        ):
            proposal.status_reason = reason
        if review:
            proposal.reviewed_by_label = actor.label
            proposal.reviewed_by_user_id = actor.user_id
            proposal.reviewed_at = clock.now()
        write_audit(
            session,
            clock,
            action=audit_action,
            entity_type=ENTITY,
            entity_id=proposal.id,
            before=before,
            after=state(proposal),
            reason=reason,
            actor=actor,
            scope_facility_ids={proposal.facility_id},
        )


def approve(
    session: Session,
    clock: Clock,
    policy: Policy,
    proposal_id: uuid.UUID,
    comment: str | None,
    actor: ActorContext,
) -> None:
    simple(
        session,
        clock,
        policy,
        proposal_id,
        allowed=(ProcurementStatus.PROPOSED,),
        target=ProcurementStatus.APPROVED,
        action="approve",
        audit_action="PROCUREMENT_APPROVED",
        reason=comment or None,
        review=True,
        actor=actor,
    )


def reject(
    session: Session,
    clock: Clock,
    policy: Policy,
    proposal_id: uuid.UUID,
    reason: str,
    actor: ActorContext,
) -> None:
    simple(
        session,
        clock,
        policy,
        proposal_id,
        allowed=(ProcurementStatus.PROPOSED,),
        target=ProcurementStatus.REJECTED,
        action="reject",
        audit_action="PROCUREMENT_REJECTED",
        reason=reason,
        review=True,
        actor=actor,
    )


def cancel(
    session: Session,
    clock: Clock,
    policy: Policy,
    proposal_id: uuid.UUID,
    reason: str,
    actor: ActorContext,
) -> None:
    simple(
        session,
        clock,
        policy,
        proposal_id,
        allowed=(ProcurementStatus.PROPOSED, ProcurementStatus.APPROVED),
        target=ProcurementStatus.CANCELLED,
        action="cancel",
        audit_action="PROCUREMENT_CANCELLED",
        reason=reason,
        review=False,
        actor=actor,
    )
