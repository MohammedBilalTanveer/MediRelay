"""Scoped user administration and auditable account lifecycle operations (API_CONTRACT §3.2a).

Stable public interface. `scope` decides who an administrator may manage (D-071, D-075),
`assignments` changes roles and memberships, `queries` serves read views and `lifecycle` holds
the audited commands.
"""

from app.services.admin_users.lifecycle import (
    activate_user,
    add_membership,
    reject_user,
    remove_membership,
    reset_user_password,
    revoke_user_role,
    set_user_role,
    set_user_status,
)
from app.services.admin_users.queries import access_options, admin_user_out, get_user, list_users

__all__ = [
    "access_options",
    "activate_user",
    "add_membership",
    "admin_user_out",
    "get_user",
    "list_users",
    "reject_user",
    "remove_membership",
    "reset_user_password",
    "revoke_user_role",
    "set_user_role",
    "set_user_status",
]
