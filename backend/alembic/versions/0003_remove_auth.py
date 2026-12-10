"""No-login demo (v4, DECISIONS D-044): remove users/roles and user foreign keys.

Forward migration; 0002 stays as committed history. Attribution becomes static demo metadata:
proposals and scenario runs carry `created_source` and `reviewed_by_label`; audit logs carry
`actor_type` and `actor_label`; ledger movements carry `actor_label`. None of these identify a
verified person.

Rows that predate this migration are labelled "Pre-v4 record (migrated)". The demo re-seed
replaces them anyway. The downgrade recreates the auth tables and nullable user columns, but
it is lossy: the original user links are gone.

Revision ID: 0003_remove_auth
Revises: 0002_domain_schema
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_remove_auth"
down_revision: str | None = "0002_domain_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MIGRATED_LABEL = "Pre-v4 record (migrated)"
DEMO_OPERATOR_LABEL = "Demo Operator — simulated"
CREATED_SOURCES = "('demo_ui', 'assistant_read_only', 'seed')"
ACTOR_TYPES = "('demo_operator', 'system', 'seed')"


def _drop_user_fk(table: str, column: str) -> None:
    op.drop_constraint(op.f(f"fk_{table}_{column}_users"), table, type_="foreignkey")
    op.drop_column(table, column)


def _add_created_source(table: str) -> None:
    op.add_column(
        table,
        sa.Column("created_source", sa.String(32), nullable=False, server_default="seed"),
    )
    op.alter_column(table, "created_source", server_default=None)
    op.create_check_constraint(
        "created_source_valid", table, f"created_source IN {CREATED_SOURCES}"
    )


def upgrade() -> None:
    # Proposals: drop user links and the identity-based separation-of-duties check.
    for table in ("transfer_proposals", "procurement_proposals"):
        op.drop_constraint(op.f(f"ck_{table}_separation_of_duties"), table, type_="check")
        _drop_user_fk(table, "created_by")
        _drop_user_fk(table, "reviewed_by")
        _add_created_source(table)
        op.add_column(table, sa.Column("reviewed_by_label", sa.String(64), nullable=True))
        op.execute(
            sa.text(
                f"UPDATE {table} SET reviewed_by_label = :label WHERE reviewed_at IS NOT NULL"
            ).bindparams(label=DEMO_OPERATOR_LABEL)
        )

    _drop_user_fk("scenario_runs", "created_by")
    _add_created_source("scenario_runs")

    # The ledger gets a nullable static label.
    _drop_user_fk("inventory_movements", "actor_user_id")
    op.add_column("inventory_movements", sa.Column("actor_label", sa.String(64), nullable=True))

    # Audit log: ADD COLUMN ... DEFAULT fills existing rows without firing the append-only
    # row trigger.
    _drop_user_fk("audit_logs", "actor_user_id")
    op.add_column(
        "audit_logs",
        sa.Column("actor_type", sa.String(16), nullable=False, server_default="seed"),
    )
    op.add_column(
        "audit_logs",
        sa.Column("actor_label", sa.String(64), nullable=False, server_default=MIGRATED_LABEL),
    )
    op.alter_column("audit_logs", "actor_type", server_default=None)
    op.alter_column("audit_logs", "actor_label", server_default=None)
    op.create_check_constraint("actor_type_valid", "audit_logs", f"actor_type IN {ACTOR_TYPES}")

    op.drop_table("users")
    op.drop_table("roles")


def downgrade() -> None:
    op.create_table(
        "roles",
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "code IN ('regional_coordinator', 'facility_pharmacist', 'approver', 'admin')",
            name=op.f("ck_roles_code_valid"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_roles")),
        sa.UniqueConstraint("code", name=op.f("uq_roles_code")),
    )
    op.create_table(
        "users",
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("display_name", sa.String(length=100), nullable=False),
        sa.Column("role_id", sa.Uuid(), nullable=False),
        sa.Column("facility_id", sa.Uuid(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("email = lower(email)", name=op.f("ck_users_email_lowercase")),
        sa.ForeignKeyConstraint(
            ["facility_id"], ["facilities.id"], name=op.f("fk_users_facility_id_facilities")
        ),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], name=op.f("fk_users_role_id_roles")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )

    def add_user_fk(table: str, column: str) -> None:
        op.add_column(table, sa.Column(column, sa.Uuid(), nullable=True))
        op.create_foreign_key(op.f(f"fk_{table}_{column}_users"), table, "users", [column], ["id"])

    op.drop_constraint(op.f("ck_audit_logs_actor_type_valid"), "audit_logs", type_="check")
    op.drop_column("audit_logs", "actor_label")
    op.drop_column("audit_logs", "actor_type")
    add_user_fk("audit_logs", "actor_user_id")

    op.drop_column("inventory_movements", "actor_label")
    add_user_fk("inventory_movements", "actor_user_id")

    op.drop_constraint(
        op.f("ck_scenario_runs_created_source_valid"), "scenario_runs", type_="check"
    )
    op.drop_column("scenario_runs", "created_source")
    add_user_fk("scenario_runs", "created_by")

    for table in ("transfer_proposals", "procurement_proposals"):
        op.drop_constraint(op.f(f"ck_{table}_created_source_valid"), table, type_="check")
        op.drop_column(table, "reviewed_by_label")
        op.drop_column(table, "created_source")
        add_user_fk(table, "created_by")
        add_user_fk(table, "reviewed_by")
        op.create_check_constraint(
            "separation_of_duties", table, "reviewed_by IS NULL OR reviewed_by <> created_by"
        )
