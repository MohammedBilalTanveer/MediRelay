"""Scoped administrator APIs for account lifecycle and access assignment."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import ApiAccess, ClockDep, DbSession, require_permission
from app.api.pagination import PageDep
from app.core.actors import ActorContext
from app.core.errors import PermissionDeniedError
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


def _actor(access: ApiAccess) -> ActorContext:
    if access is None:
        raise PermissionDeniedError("An authenticated administrator is required.")
    return access.actor


@router.get("", response_model=Page[AdminUserOut])
def list_users(
    session: DbSession,
    paging: PageDep,
    access: ApiAccess,
    status: Annotated[
        str | None,
        Query(pattern="^(pending_approval|active|suspended|deactivated)$"),
    ] = None,
) -> Page[AdminUserOut]:
    items, total = svc.list_users(
        session,
        _actor(access),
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
def get_access_options(session: DbSession, access: ApiAccess) -> AdminAccessOptions:
    return svc.access_options(session, _actor(access))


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
    access: ApiAccess,
) -> AdminUserOut:
    user = svc.activate_user(
        session,
        clock,
        _actor(access),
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
    access: ApiAccess,
) -> AdminUserOut:
    user = svc.reject_user(session, clock, _actor(access), user_id, body.reason)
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
    access: ApiAccess,
) -> AdminUserOut:
    user = svc.set_user_role(
        session,
        clock,
        _actor(access),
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
    access: ApiAccess,
) -> AdminUserOut:
    user = svc.revoke_user_role(session, clock, _actor(access), user_id, body.reason)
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
    access: ApiAccess,
) -> AdminUserOut:
    user = svc.set_user_status(
        session, clock, _actor(access), user_id, status="suspended", reason=body.reason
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
    access: ApiAccess,
) -> AdminUserOut:
    user = svc.set_user_status(
        session, clock, _actor(access), user_id, status="deactivated", reason=body.reason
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
    access: ApiAccess,
) -> AdminPasswordResetOut:
    temporary_password = svc.reset_user_password(
        session, clock, _actor(access), user_id, body.reason
    )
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
    access: ApiAccess,
) -> AdminUserOut:
    user = svc.add_membership(
        session, clock, _actor(access), user_id, body.facility_id, body.reason
    )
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
    access: ApiAccess,
) -> AdminUserOut:
    user = svc.remove_membership(session, clock, _actor(access), user_id, facility_id, body.reason)
    return svc.admin_user_out(session, user)


@router.get("/{user_id}", response_model=AdminUserOut)
def get_user(user_id: uuid.UUID, session: DbSession, access: ApiAccess) -> AdminUserOut:
    user = svc.get_user(session, _actor(access), user_id)
    return svc.admin_user_out(session, user)
