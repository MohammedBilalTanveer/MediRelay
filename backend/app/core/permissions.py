"""Roles, permissions and facility scope (API_CONTRACT §2).

Permissions are coarse capabilities; pharmacist capabilities are additionally limited to their
own facility by the scope helpers below (and by services for ownership rules such as
"creator may cancel").
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from enum import StrEnum

from app.algorithms.enums import Role
from app.core.errors import ForbiddenError


class Permission(StrEnum):
    NETWORK_READ = "network:read"
    REDISTRIBUTION_READ = "redistribution:read"
    TRANSFER_CREATE = "transfer:create"
    TRANSFER_REVIEW = "transfer:review"
    TRANSFER_CANCEL_ANY = "transfer:cancel_any"
    TRANSFER_DISPATCH = "transfer:dispatch"
    TRANSFER_RECEIVE = "transfer:receive"
    PROCUREMENT_CREATE = "procurement:create"
    PROCUREMENT_REVIEW = "procurement:review"
    PROCUREMENT_CANCEL_ANY = "procurement:cancel_any"
    PROCUREMENT_ORDER = "procurement:order"
    PROCUREMENT_RECEIVE = "procurement:receive"
    BATCH_STATUS_CHANGE = "batch:status"
    BATCH_UNRECALL = "batch:unrecall"
    SIMULATION_RUN = "simulation:run"
    SIMULATION_READ = "simulation:read"
    AUDIT_READ = "audit:read"
    ASSISTANT_USE = "assistant:use"


_P = Permission
ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.REGIONAL_COORDINATOR: frozenset(
        {
            _P.NETWORK_READ,
            _P.REDISTRIBUTION_READ,
            _P.TRANSFER_CREATE,
            _P.PROCUREMENT_CREATE,
            _P.SIMULATION_RUN,
            _P.SIMULATION_READ,
            _P.AUDIT_READ,
            _P.ASSISTANT_USE,
        }
    ),
    Role.FACILITY_PHARMACIST: frozenset(
        {
            _P.NETWORK_READ,  # own facility only (scope)
            _P.REDISTRIBUTION_READ,  # recipient = own facility
            _P.TRANSFER_CREATE,  # own facility is donor or recipient
            _P.TRANSFER_DISPATCH,  # donor facility
            _P.TRANSFER_RECEIVE,  # recipient facility
            _P.PROCUREMENT_CREATE,
            _P.PROCUREMENT_RECEIVE,
            _P.BATCH_STATUS_CHANGE,
            _P.SIMULATION_READ,
            _P.ASSISTANT_USE,
        }
    ),
    Role.APPROVER: frozenset(
        {
            _P.NETWORK_READ,
            _P.REDISTRIBUTION_READ,
            _P.TRANSFER_REVIEW,
            _P.TRANSFER_CANCEL_ANY,
            _P.TRANSFER_DISPATCH,
            _P.TRANSFER_RECEIVE,
            _P.PROCUREMENT_REVIEW,
            _P.PROCUREMENT_CANCEL_ANY,
            _P.PROCUREMENT_ORDER,
            _P.PROCUREMENT_RECEIVE,
            _P.BATCH_STATUS_CHANGE,
            _P.SIMULATION_RUN,
            _P.SIMULATION_READ,
            _P.AUDIT_READ,
            _P.ASSISTANT_USE,
        }
    ),
    Role.ADMIN: frozenset(Permission),
}


@dataclass(frozen=True, slots=True)
class CurrentUser:
    id: uuid.UUID
    email: str
    display_name: str
    role: Role
    facility_id: uuid.UUID | None

    @property
    def permissions(self) -> frozenset[Permission]:
        return ROLE_PERMISSIONS[self.role]

    @property
    def is_facility_scoped(self) -> bool:
        return self.role is Role.FACILITY_PHARMACIST

    def has(self, permission: Permission) -> bool:
        return permission in self.permissions

    def require(self, permission: Permission) -> None:
        if not self.has(permission):
            raise ForbiddenError("Your role does not allow this action.")

    def facility_scope(self) -> frozenset[uuid.UUID] | None:
        """Facilities this user may read: None = whole network."""
        if not self.is_facility_scoped:
            return None
        return frozenset({self.facility_id}) if self.facility_id else frozenset()

    def ensure_facility(self, facility_id: uuid.UUID) -> None:
        """403 FACILITY_SCOPE_VIOLATION when a scoped user names another facility."""
        scope = self.facility_scope()
        if scope is not None and facility_id not in scope:
            raise ForbiddenError(
                "This record belongs to a facility outside your scope.",
                code="FACILITY_SCOPE_VIOLATION",
            )
