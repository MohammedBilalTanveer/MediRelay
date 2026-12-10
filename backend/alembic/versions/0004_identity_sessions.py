"""Add forward-only identity, scope, role and opaque session tables.

Revision ID: 0004_identity_sessions
Revises: 0003_remove_auth
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_identity_sessions"
down_revision: str | None = "0003_remove_auth"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ORG_ID = uuid.UUID("6f0d54a7-5a11-4a78-a8c5-1ec1bb9b5d31")
ROLE_IDS = {
    "system_admin": uuid.UUID("bce8a3a9-2ad7-4b54-af5d-d62c48e7a91a"),
    "organization_admin": uuid.UUID("2f5d8dd7-4ae7-4d05-bfc8-bb6a9ca60a6e"),
    "facility_manager": uuid.UUID("c3ea9f89-a3cc-48b2-aef0-9d8f3ee7fc6a"),
    "inventory_officer": uuid.UUID("0f7ebf6e-1fb2-4da4-9eac-a7a388909fe5"),
    "procurement_officer": uuid.UUID("d9a4f6a8-2ee8-4d11-a0f4-dfc7bd44bb20"),
    "approver": uuid.UUID("6eeb8a32-c622-4fb8-aeab-f2f9e38f9b8a"),
    "viewer": uuid.UUID("79c04f6c-c33d-41ea-a8d7-b51e4c81a4fe"),
}

PERMISSIONS = (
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

ROLE_PERMISSION_MAP = {
    "viewer": (
        "dashboard.read_network",
        "facility.read",
        "inventory.read",
        "forecast.read",
        "expiry.read",
        "redistribution.recommend",
        "transfer.proposal.read",
        "procurement.recommendation.read",
        "simulation.read",
    ),
    "inventory_officer": (
        "dashboard.read_network",
        "facility.read",
        "inventory.read",
        "inventory.adjust",
        "inventory.batch_status.update",
        "forecast.read",
        "expiry.read",
        "redistribution.recommend",
        "transfer.proposal.read",
        "simulation.read",
    ),
    "facility_manager": (
        "dashboard.read_network",
        "facility.read",
        "inventory.read",
        "inventory.adjust",
        "inventory.batch_status.update",
        "forecast.read",
        "expiry.read",
        "redistribution.recommend",
        "transfer.proposal.create",
        "transfer.proposal.read",
        "transfer.proposal.cancel",
        "procurement.recommendation.read",
        "procurement.proposal.create",
        "simulation.run",
        "simulation.read",
    ),
    "procurement_officer": (
        "dashboard.read_network",
        "facility.read",
        "inventory.read",
        "forecast.read",
        "expiry.read",
        "procurement.recommendation.read",
        "procurement.proposal.create",
        "procurement.order",
        "procurement.receive",
        "simulation.read",
    ),
    "approver": (
        "dashboard.read_network",
        "facility.read",
        "inventory.read",
        "forecast.read",
        "expiry.read",
        "redistribution.recommend",
        "transfer.proposal.read",
        "transfer.proposal.approve",
        "transfer.proposal.reject",
        "procurement.recommendation.read",
        "procurement.proposal.approve",
        "simulation.read",
        "audit.read",
    ),
    "organization_admin": tuple(PERMISSIONS),
    "system_admin": tuple(PERMISSIONS),
}


def upgrade() -> None:
    op.create_table(
        "organizations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('active', 'suspended')",
            name=op.f("ck_organizations_status_valid"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organizations")),
        sa.UniqueConstraint("code", name=op.f("uq_organizations_code")),
    )
    op.bulk_insert(
        sa.table(
            "organizations",
            sa.column("id", sa.Uuid()),
            sa.column("code", sa.String()),
            sa.column("name", sa.String()),
            sa.column("status", sa.String()),
        ),
        [
            {
                "id": ORG_ID,
                "code": "MEDIRELAY",
                "name": "MediRelay Organization",
                "status": "active",
            }
        ],
    )
    op.add_column(
        "facilities",
        sa.Column("organization_id", sa.Uuid(), nullable=True),
    )
    op.execute(
        sa.text(
            "UPDATE facilities SET organization_id = :org_id WHERE organization_id IS NULL"
        ).bindparams(org_id=ORG_ID)
    )
    op.alter_column("facilities", "organization_id", nullable=False)
    op.create_foreign_key(
        op.f("fk_facilities_organization_id_organizations"),
        "facilities",
        "organizations",
        ["organization_id"],
        ["id"],
    )

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("display_name", sa.String(length=100), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("password_changed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "must_change_password",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('pending_approval', 'active', 'suspended', 'deactivated')",
            name=op.f("ck_users_status_valid"),
        ),
        sa.CheckConstraint("email = lower(email)", name=op.f("ck_users_email_normalized")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )
    op.create_table(
        "roles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_roles")),
        sa.UniqueConstraint("code", name=op.f("uq_roles_code")),
    )
    op.create_table(
        "permissions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_permissions")),
        sa.UniqueConstraint("code", name=op.f("uq_permissions_code")),
    )
    op.create_table(
        "role_permissions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("role_id", sa.Uuid(), nullable=False),
        sa.Column("permission_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["permission_id"],
            ["permissions.id"],
            name=op.f("fk_role_permissions_permission_id_permissions"),
        ),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["roles.id"],
            name=op.f("fk_role_permissions_role_id_roles"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_role_permissions")),
        sa.UniqueConstraint(
            "role_id",
            "permission_id",
            name=op.f("uq_role_permissions"),
        ),
    )
    op.create_table(
        "user_facility_memberships",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("facility_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('active', 'revoked')",
            name=op.f("ck_membership_status_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["facility_id"], ["facilities.id"], name=op.f("fk_membership_facility_id_facilities")
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_membership_organization_id_organizations"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_membership_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_facility_memberships")),
        sa.UniqueConstraint(
            "user_id",
            "organization_id",
            "facility_id",
            name=op.f("uq_user_facility_membership"),
        ),
    )
    op.create_index(
        "ix_membership_facility",
        "user_facility_memberships",
        ["facility_id"],
        unique=False,
    )
    op.create_index(
        "ix_membership_user_org",
        "user_facility_memberships",
        ["user_id", "organization_id"],
        unique=False,
    )
    op.create_table(
        "user_role_assignments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("role_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("facility_id", sa.Uuid(), nullable=True),
        sa.Column("assigned_by", sa.Uuid(), nullable=True),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["assigned_by"], ["users.id"], name=op.f("fk_assignment_assigned_by_users")
        ),
        sa.ForeignKeyConstraint(
            ["facility_id"], ["facilities.id"], name=op.f("fk_assignment_facility_id_facilities")
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_assignment_organization_id_organizations"),
        ),
        sa.ForeignKeyConstraint(
            ["role_id"], ["roles.id"], name=op.f("fk_assignment_role_id_roles")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_assignment_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_role_assignments")),
        sa.UniqueConstraint(
            "user_id",
            "role_id",
            "organization_id",
            "facility_id",
            name=op.f("uq_user_role_assignment"),
        ),
    )
    op.create_index(
        "ix_role_assignment_scope",
        "user_role_assignments",
        ["organization_id", "facility_id"],
        unique=False,
    )
    op.create_index(
        "ix_role_assignment_user",
        "user_role_assignments",
        ["user_id"],
        unique=False,
    )
    op.create_table(
        "sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("hashed_session_id", sa.String(length=64), nullable=False),
        sa.Column("hashed_csrf_token", sa.String(length=64), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("idle_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("absolute_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ip_metadata", sa.String(length=128), nullable=True),
        sa.Column("user_agent_summary", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "idle_expires_at > created_at",
            name=op.f("ck_sessions_idle_expiry_valid"),
        ),
        sa.CheckConstraint(
            "absolute_expires_at >= idle_expires_at",
            name=op.f("ck_sessions_absolute_expiry_valid"),
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_sessions_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sessions")),
        sa.UniqueConstraint("hashed_session_id", name=op.f("uq_sessions_hashed_id")),
    )
    op.create_index(
        "ix_sessions_expiry", "sessions", ["idle_expires_at", "absolute_expires_at"], unique=False
    )
    op.create_index("ix_sessions_user", "sessions", ["user_id"], unique=False)

    role_rows = [
        {"id": role_id, "code": code, "name": code.replace("_", " ").title()}
        for code, role_id in ROLE_IDS.items()
    ]
    op.bulk_insert(
        sa.table(
            "roles",
            sa.column("id", sa.Uuid()),
            sa.column("code", sa.String()),
            sa.column("name", sa.String()),
        ),
        role_rows,
    )
    permission_rows = [
        {
            "id": uuid.uuid5(uuid.NAMESPACE_URL, f"medirelay.permission:{code}"),
            "code": code,
            "name": code,
        }
        for code in PERMISSIONS
    ]
    op.bulk_insert(
        sa.table(
            "permissions",
            sa.column("id", sa.Uuid()),
            sa.column("code", sa.String()),
            sa.column("name", sa.String()),
        ),
        permission_rows,
    )
    for role_code, permission_codes in ROLE_PERMISSION_MAP.items():
        role_id = ROLE_IDS[role_code]
        for permission_code in permission_codes:
            permission_id = uuid.uuid5(
                uuid.NAMESPACE_URL,
                f"medirelay.permission:{permission_code}",
            )
            op.execute(
                sa.text(
                    "INSERT INTO role_permissions (id, role_id, permission_id) "
                    "VALUES (:id, :role_id, :permission_id)"
                ).bindparams(
                    id=uuid.uuid4(),
                    role_id=role_id,
                    permission_id=permission_id,
                )
            )

    for table, column in (
        ("transfer_proposals", "created_by"),
        ("transfer_proposals", "reviewed_by"),
        ("procurement_proposals", "created_by"),
        ("procurement_proposals", "reviewed_by"),
        ("scenario_runs", "created_by"),
        ("audit_logs", "actor_user_id"),
        ("inventory_movements", "actor_user_id"),
    ):
        op.add_column(table, sa.Column(column, sa.Uuid(), nullable=True))
        op.create_foreign_key(
            op.f(f"fk_{table}_{column}_users"),
            table,
            "users",
            [column],
            ["id"],
        )


def downgrade() -> None:
    for table, column in (
        ("transfer_proposals", "created_by"),
        ("transfer_proposals", "reviewed_by"),
        ("procurement_proposals", "created_by"),
        ("procurement_proposals", "reviewed_by"),
        ("scenario_runs", "created_by"),
        ("audit_logs", "actor_user_id"),
        ("inventory_movements", "actor_user_id"),
    ):
        op.drop_constraint(
            op.f(f"fk_{table}_{column}_users"),
            table,
            type_="foreignkey",
        )
        op.drop_column(table, column)
    op.drop_index("ix_sessions_user", table_name="sessions")
    op.drop_index("ix_sessions_expiry", table_name="sessions")
    op.drop_table("sessions")
    op.drop_index(
        "ix_role_assignment_user",
        table_name="user_role_assignments",
    )
    op.drop_index(
        "ix_role_assignment_scope",
        table_name="user_role_assignments",
    )
    op.drop_table("user_role_assignments")
    op.drop_index(
        "ix_membership_facility",
        table_name="user_facility_memberships",
    )
    op.drop_index(
        "ix_membership_user_org",
        table_name="user_facility_memberships",
    )
    op.drop_table("user_facility_memberships")
    op.drop_table("role_permissions")
    op.drop_table("permissions")
    op.drop_table("roles")
    op.drop_table("users")
    op.drop_constraint(
        op.f("fk_facilities_organization_id_organizations"),
        "facilities",
        type_="foreignkey",
    )
    op.drop_column("facilities", "organization_id")
    op.drop_table("organizations")
