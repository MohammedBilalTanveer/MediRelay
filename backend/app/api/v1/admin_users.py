"""Scoped administrator APIs for account lifecycle and access assignment."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import ClockDep, DbSession, SignedInAccess, require_permission
from app.api.pagination import PageDep
from app.models.identity import AccountStatus
from app.schemas.admin_users import (
    AdminAccessOptions,
    AdminMembershipBody,
    AdminPasswordResetOut,
    AdminReason,
    AdminRoleAssignment,
    AdminUserOut,
)
from app.schemas.refs import Page
from app.services import admin_users as svc

router = APIRouter(
    prefix="/admin/users",
    tags=["user administration"],
    dependencies=[require_permission("user.read")],
)


@router.get("", response_model=Page[AdminUserOut])
def list_users(
    session: DbSession,
    paging: PageDep,
    access: SignedInAccess,
    status: Annotated[
        str | None,
        Query(pattern="^(pending_approval|active|suspended|deactivated)$"),
    ] = None,
) -> Page[AdminUserOut]:
    items, total = svc.list_users(
        session,
        access.actor,
        offset=paging.offset,
        page_size=paging.page_size,
        status=status,
    )
    return Page(
        items=items,
        total=total,
        page=paging.page,
        page_size=paging.page_size,
    )


@router.get("/access-options", response_model=AdminAccessOptions)
def get_access_options(session: DbSession, access: SignedInAccess) -> AdminAccessOptions:
    return svc.access_options(session, access.actor)


@router.post(
    "/{user_id}/activate",
    response_model=AdminUserOut,
    dependencies=[require_permission("user.approve")],
)
def activate_user(
    user_id: uuid.UUID,
    body: AdminRoleAssignment,
    session: DbSession,
    clock: ClockDep,
    access: SignedInAccess,
) -> AdminUserOut:
    user = svc.activate_user(
        session,
        clock,
        access.actor,
        user_id,
        role_code=body.role_code,
        organization_id=body.organization_id,
        facility_id=body.facility_id,
        facility_ids=body.facility_ids,
        reason=body.reason,
    )
    return svc.admin_user_out(session, user)


@router.post(
    "/{user_id}/reject",
    response_model=AdminUserOut,
    dependencies=[require_permission("user.approve")],
)
def reject_user(
    user_id: uuid.UUID,
    body: AdminReason,
    session: DbSession,
    clock: ClockDep,
    access: SignedInAccess,
) -> AdminUserOut:
    user = svc.reject_user(session, clock, access.actor, user_id, body.reason)
    return svc.admin_user_out(session, user)


@router.put(
    "/{user_id}/role",
    response_model=AdminUserOut,
    dependencies=[require_permission("user.role.assign")],
)
def set_user_role(
    user_id: uuid.UUID,
    body: AdminRoleAssignment,
    session: DbSession,
    clock: ClockDep,
    access: SignedInAccess,
) -> AdminUserOut:
    user = svc.set_user_role(
        session,
        clock,
        access.actor,
        user_id,
        role_code=body.role_code,
        organization_id=body.organization_id,
        facility_id=body.facility_id,
        facility_ids=body.facility_ids,
        reason=body.reason,
    )
    return svc.admin_user_out(session, user)


@router.post(
    "/{user_id}/role/revoke",
    response_model=AdminUserOut,
    dependencies=[require_permission("user.role.assign")],
)
def revoke_user_role(
    user_id: uuid.UUID,
    body: AdminReason,
    session: DbSession,
    clock: ClockDep,
    access: SignedInAccess,
) -> AdminUserOut:
    user = svc.revoke_user_role(session, clock, access.actor, user_id, body.reason)
    return svc.admin_user_out(session, user)


@router.post(
    "/{user_id}/suspend",
    response_model=AdminUserOut,
    dependencies=[require_permission("user.suspend")],
)
def suspend_user(
    user_id: uuid.UUID,
    body: AdminReason,
    session: DbSession,
    clock: ClockDep,
    access: SignedInAccess,
) -> AdminUserOut:
    user = svc.set_user_status(
        session, clock, access.actor, user_id, status=AccountStatus.SUSPENDED, reason=body.reason
    )
    return svc.admin_user_out(session, user)


@router.post(
    "/{user_id}/deactivate",
    response_model=AdminUserOut,
    dependencies=[require_permission("user.deactivate")],
)
def deactivate_user(
    user_id: uuid.UUID,
    body: AdminReason,
    session: DbSession,
    clock: ClockDep,
    access: SignedInAccess,
) -> AdminUserOut:
    user = svc.set_user_status(
        session, clock, access.actor, user_id, status=AccountStatus.DEACTIVATED, reason=body.reason
    )
    return svc.admin_user_out(session, user)


@router.post(
    "/{user_id}/password-reset",
    response_model=AdminPasswordResetOut,
    dependencies=[require_permission("user.password.reset")],
)
def reset_password(
    user_id: uuid.UUID,
    body: AdminReason,
    session: DbSession,
    clock: ClockDep,
    access: SignedInAccess,
) -> AdminPasswordResetOut:
    temporary_password = svc.reset_user_password(session, clock, access.actor, user_id, body.reason)
    return AdminPasswordResetOut(
        temporary_password=temporary_password,
        must_change_password=True,
    )


@router.post(
    "/{user_id}/memberships",
    response_model=AdminUserOut,
    dependencies=[require_permission("user.membership.assign")],
)
def add_membership(
    user_id: uuid.UUID,
    body: AdminMembershipBody,
    session: DbSession,
    clock: ClockDep,
    access: SignedInAccess,
) -> AdminUserOut:
    user = svc.add_membership(session, clock, access.actor, user_id, body.facility_id, body.reason)
    return svc.admin_user_out(session, user)


@router.delete(
    "/{user_id}/memberships/{facility_id}",
    response_model=AdminUserOut,
    dependencies=[require_permission("user.membership.assign")],
)
def remove_membership(
    user_id: uuid.UUID,
    facility_id: uuid.UUID,
    body: AdminReason,
    session: DbSession,
    clock: ClockDep,
    access: SignedInAccess,
) -> AdminUserOut:
    user = svc.remove_membership(session, clock, access.actor, user_id, facility_id, body.reason)
    return svc.admin_user_out(session, user)


@router.get("/{user_id}", response_model=AdminUserOut)
def get_user(user_id: uuid.UUID, session: DbSession, access: SignedInAccess) -> AdminUserOut:
    user = svc.get_user(session, access.actor, user_id)
    return svc.admin_user_out(session, user)
