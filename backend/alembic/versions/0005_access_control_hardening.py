"""Harden role access and add operation-level attribution.

Revision ID: 0005_access_control_hardening
Revises: 0004_identity_sessions
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_access_control_hardening"
down_revision: str | None = "0004_identity_sessions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

LOGISTICS_ROLE_ID = uuid.UUID("9b7b76fd-58f7-4e4b-b417-40ecaf4ba279")
NEW_PERMISSIONS = (
    "user.approve",
    "user.deactivate",
    "user.membership.assign",
    "user.password.reset",
    "demo.reset",
)

ORGANIZATION_ADMIN_PERMISSIONS = (
    "dashboard.read_network",
    "facility.read",
    "audit.read",
    "user.read",
    "user.approve",
    "user.suspend",
    "user.deactivate",
    "user.role.assign",
    "user.membership.assign",
    "user.password.reset",
)

LOGISTICS_PERMISSIONS = (
    "dashboard.read_network",
    "facility.read",
    "inventory.read",
    "transfer.proposal.read",
    "transfer.dispatch",
    "transfer.receive",
    "procurement.receive",
    "simulation.read",
)


def _permission_id(code: str) -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_URL, f"medirelay.permission:{code}")


def _replace_role_permissions(role_code: str, permission_codes: tuple[str, ...]) -> None:
    connection = op.get_bind()
    role_id = connection.execute(
        sa.text("SELECT id FROM roles WHERE code = :code"), {"code": role_code}
    ).scalar_one()
    connection.execute(
        sa.text("DELETE FROM role_permissions WHERE role_id = :role_id"),
        {"role_id": role_id},
    )
    for code in permission_codes:
        connection.execute(
            sa.text(
                "INSERT INTO role_permissions (id, role_id, permission_id) "
                "VALUES (:id, :role_id, :permission_id)"
            ),
            {
                "id": uuid.uuid4(),
                "role_id": role_id,
                "permission_id": _permission_id(code),
            },
        )


def upgrade() -> None:
    connection = op.get_bind()
    duplicate_users = (
        connection.execute(
            sa.text(
                "SELECT user_id FROM user_role_assignments "
                "WHERE revoked_at IS NULL GROUP BY user_id HAVING count(*) > 1 LIMIT 1"
            )
        )
        .scalars()
        .all()
    )
    if duplicate_users:
        raise RuntimeError(
            "Resolve users with multiple active role assignments before applying "
            "0005_access_control_hardening."
        )

    op.add_column(
        "transfer_proposals",
        sa.Column("dispatched_by_user_id", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "transfer_proposals",
        sa.Column("received_by_user_id", sa.Uuid(), nullable=True),
    )
    op.create_foreign_key(
        op.f("fk_transfer_proposals_dispatched_by_user_id_users"),
        "transfer_proposals",
        "users",
        ["dispatched_by_user_id"],
        ["id"],
    )
    op.create_foreign_key(
        op.f("fk_transfer_proposals_received_by_user_id_users"),
        "transfer_proposals",
        "users",
        ["received_by_user_id"],
        ["id"],
    )

    op.add_column(
        "procurement_proposals",
        sa.Column("ordered_by_user_id", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "procurement_proposals",
        sa.Column("received_by_user_id", sa.Uuid(), nullable=True),
    )
    op.create_foreign_key(
        op.f("fk_procurement_proposals_ordered_by_user_id_users"),
        "procurement_proposals",
        "users",
        ["ordered_by_user_id"],
        ["id"],
    )
    op.create_foreign_key(
        op.f("fk_procurement_proposals_received_by_user_id_users"),
        "procurement_proposals",
        "users",
        ["received_by_user_id"],
        ["id"],
    )

    op.add_column("audit_logs", sa.Column("actor_role_code", sa.String(length=32), nullable=True))
    op.add_column(
        "audit_logs",
        sa.Column(
            "scope_organization_ids",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column(
        "audit_logs",
        sa.Column(
            "scope_facility_ids",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_audit_logs_scope_organizations",
        "audit_logs",
        ["scope_organization_ids"],
        postgresql_using="gin",
    )
    op.create_index(
        "ix_audit_logs_scope_facilities",
        "audit_logs",
        ["scope_facility_ids"],
        postgresql_using="gin",
    )

    op.create_index(
        "uq_user_role_assignments_active_user",
        "user_role_assignments",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("revoked_at IS NULL"),
    )
    op.create_index(
        "ix_users_status_created",
        "users",
        ["status", "created_at"],
    )

    op.bulk_insert(
        sa.table(
            "roles",
            sa.column("id", sa.Uuid()),
            sa.column("code", sa.String()),
            sa.column("name", sa.String()),
        ),
        [
            {
                "id": LOGISTICS_ROLE_ID,
                "code": "logistics_officer",
                "name": "Logistics Officer",
            }
        ],
    )
    op.bulk_insert(
        sa.table(
            "permissions",
            sa.column("id", sa.Uuid()),
            sa.column("code", sa.String()),
            sa.column("name", sa.String()),
        ),
        [{"id": _permission_id(code), "code": code, "name": code} for code in NEW_PERMISSIONS],
    )
    system_admin_id = connection.execute(
        sa.text("SELECT id FROM roles WHERE code = 'system_admin'")
    ).scalar_one()
    for code in NEW_PERMISSIONS:
        connection.execute(
            sa.text(
                "INSERT INTO role_permissions (id, role_id, permission_id) "
                "VALUES (:id, :role_id, :permission_id)"
            ),
            {
                "id": uuid.uuid4(),
                "role_id": system_admin_id,
                "permission_id": _permission_id(code),
            },
        )
    _replace_role_permissions("organization_admin", ORGANIZATION_ADMIN_PERMISSIONS)
    _replace_role_permissions(
        "procurement_officer",
        (
            "dashboard.read_network",
            "facility.read",
            "inventory.read",
            "forecast.read",
            "expiry.read",
            "procurement.recommendation.read",
            "procurement.proposal.create",
            "procurement.order",
            "simulation.read",
        ),
    )
    for code in LOGISTICS_PERMISSIONS:
        connection.execute(
            sa.text(
                "INSERT INTO role_permissions (id, role_id, permission_id) "
                "VALUES (:id, :role_id, :permission_id)"
            ),
            {
                "id": uuid.uuid4(),
                "role_id": LOGISTICS_ROLE_ID,
                "permission_id": _permission_id(code),
            },
        )


def downgrade() -> None:
    connection = op.get_bind()
    logistics_assignments = connection.execute(
        sa.text("SELECT count(*) FROM user_role_assignments WHERE role_id = :role_id"),
        {"role_id": LOGISTICS_ROLE_ID},
    ).scalar_one()
    if logistics_assignments:
        raise RuntimeError(
            "Reassign users away from logistics_officer before downgrading "
            "0005_access_control_hardening."
        )
    for code in NEW_PERMISSIONS:
        connection.execute(
            sa.text(
                "DELETE FROM role_permissions WHERE permission_id = "
                "(SELECT id FROM permissions WHERE code = :code)"
            ),
            {"code": code},
        )
    connection.execute(
        sa.text("DELETE FROM role_permissions WHERE role_id = :role_id"),
        {"role_id": LOGISTICS_ROLE_ID},
    )
    organization_admin_id = connection.execute(
        sa.text("SELECT id FROM roles WHERE code = 'organization_admin'")
    ).scalar_one()
    connection.execute(
        sa.text("DELETE FROM role_permissions WHERE role_id = :role_id"),
        {"role_id": organization_admin_id},
    )
    legacy_permissions = (
        "dashboard.read_network",
        "facility.read",
        "facility.manage",
        "inventory.read",
        "inventory.adjust",
        "inventory.batch_status.update",
        "forecast.read",
        "expiry.read",
        "redistribution.recommend",
        "transfer.proposal.create",
        "transfer.proposal.read",
        "transfer.proposal.approve",
        "transfer.proposal.reject",
        "transfer.proposal.cancel",
        "transfer.dispatch",
        "transfer.receive",
        "procurement.recommendation.read",
        "procurement.proposal.create",
        "procurement.proposal.approve",
        "procurement.order",
        "procurement.receive",
        "simulation.run",
        "simulation.read",
        "audit.read",
        "user.invite",
        "user.read",
        "user.suspend",
        "user.role.assign",
        "data.import",
        "data.export",
    )
    for code in legacy_permissions:
        connection.execute(
            sa.text(
                "INSERT INTO role_permissions (id, role_id, permission_id) "
                "VALUES (:id, :role_id, (SELECT id FROM permissions WHERE code = :code))"
            ),
            {"id": uuid.uuid4(), "role_id": organization_admin_id, "code": code},
        )
    procurement_officer_id = connection.execute(
        sa.text("SELECT id FROM roles WHERE code = 'procurement_officer'")
    ).scalar_one()
    connection.execute(
        sa.text(
            "INSERT INTO role_permissions (id, role_id, permission_id) "
            "VALUES (:id, :role_id, "
            "(SELECT id FROM permissions WHERE code = 'procurement.receive')) "
            "ON CONFLICT (role_id, permission_id) DO NOTHING"
        ),
        {"id": uuid.uuid4(), "role_id": procurement_officer_id},
    )
    connection.execute(
        sa.text("DELETE FROM roles WHERE id = :role_id"),
        {"role_id": LOGISTICS_ROLE_ID},
    )
    for code in NEW_PERMISSIONS:
        connection.execute(
            sa.text("DELETE FROM permissions WHERE code = :code"),
            {"code": code},
        )
    op.drop_index("ix_users_status_created", table_name="users")
    op.drop_index("uq_user_role_assignments_active_user", table_name="user_role_assignments")
    op.drop_index("ix_audit_logs_scope_facilities", table_name="audit_logs")
    op.drop_index("ix_audit_logs_scope_organizations", table_name="audit_logs")
    op.drop_column("audit_logs", "scope_facility_ids")
    op.drop_column("audit_logs", "scope_organization_ids")
    op.drop_column("audit_logs", "actor_role_code")
    for table, column in (
        ("procurement_proposals", "received_by_user_id"),
        ("procurement_proposals", "ordered_by_user_id"),
        ("transfer_proposals", "received_by_user_id"),
        ("transfer_proposals", "dispatched_by_user_id"),
    ):
        op.drop_constraint(op.f(f"fk_{table}_{column}_users"), table, type_="foreignkey")
        op.drop_column(table, column)
