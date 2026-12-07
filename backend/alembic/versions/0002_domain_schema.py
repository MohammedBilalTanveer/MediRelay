"""Domain schema (M2): reference data, inventory, ledger, workflows, audit, scenarios.

Tables, constraints and indexes follow docs/ARCHITECTURE.md §3; enum CHECKs mirror
DOMAIN_RULES §1. Audit logs are append-only at the database level (I5): a trigger rejects
UPDATE and DELETE (TRUNCATE is still allowed for the demo re-seed).

Revision ID: 0002_domain_schema
Revises: 0001_baseline
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

AUDIT_GUARD_FUNCTION = """
CREATE FUNCTION audit_logs_append_only() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'audit_logs is append-only (% rejected)', TG_OP
        USING ERRCODE = 'insufficient_privilege';
END;
$$;
"""
AUDIT_GUARD_TRIGGER = """
CREATE TRIGGER audit_logs_append_only
BEFORE UPDATE OR DELETE ON audit_logs
FOR EACH ROW EXECUTE FUNCTION audit_logs_append_only();
"""

revision: str = "0002_domain_schema"
down_revision: str | None = "0001_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "facilities",
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("facility_type", sa.String(length=32), nullable=False),
        sa.Column("region", sa.String(length=80), nullable=False),
        sa.Column("latitude", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("longitude", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("priority_tier", sa.SmallInteger(), nullable=False),
        sa.Column("has_cold_chain_storage", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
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
        sa.CheckConstraint(
            "facility_type IN ('regional_hospital', 'district_hospital', 'community_health_centre', 'primary_clinic', 'central_store')",
            name=op.f("ck_facilities_facility_type_valid"),
        ),
        sa.CheckConstraint(
            "status IN ('active', 'temporarily_closed', 'inactive')",
            name=op.f("ck_facilities_status_valid"),
        ),
        sa.CheckConstraint(
            "latitude BETWEEN -90 AND 90", name=op.f("ck_facilities_latitude_range")
        ),
        sa.CheckConstraint(
            "longitude BETWEEN -180 AND 180", name=op.f("ck_facilities_longitude_range")
        ),
        sa.CheckConstraint(
            "priority_tier BETWEEN 1 AND 3", name=op.f("ck_facilities_priority_tier_range")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_facilities")),
        sa.UniqueConstraint("code", name=op.f("uq_facilities_code")),
    )
    op.create_table(
        "medicines",
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("active_ingredient", sa.String(length=160), nullable=False),
        sa.Column("strength", sa.String(length=64), nullable=False),
        sa.Column("dosage_form", sa.String(length=64), nullable=False),
        sa.Column("route", sa.String(length=32), nullable=False),
        sa.Column("base_unit", sa.String(length=32), nullable=False),
        sa.Column("units_per_pack", sa.Integer(), nullable=True),
        sa.Column("storage_requirement", sa.String(length=32), nullable=False),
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
        sa.CheckConstraint(
            "storage_requirement IN ('room_temperature', 'cold_chain')",
            name=op.f("ck_medicines_storage_requirement_valid"),
        ),
        sa.CheckConstraint(
            "units_per_pack IS NULL OR units_per_pack > 0",
            name=op.f("ck_medicines_units_per_pack_positive"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_medicines")),
        sa.UniqueConstraint("code", name=op.f("uq_medicines_code")),
    )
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
        "suppliers",
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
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
        sa.CheckConstraint(
            "status IN ('active', 'inactive')", name=op.f("ck_suppliers_status_valid")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_suppliers")),
        sa.UniqueConstraint("code", name=op.f("uq_suppliers_code")),
    )
    op.create_table(
        "consumption_records",
        sa.Column("facility_id", sa.Uuid(), nullable=False),
        sa.Column("medicine_id", sa.Uuid(), nullable=False),
        sa.Column("consumption_date", sa.Date(), nullable=False),
        sa.Column("quantity_consumed", sa.Integer(), nullable=True),
        sa.Column("data_status", sa.String(length=16), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(data_status = 'missing' AND quantity_consumed IS NULL) OR (data_status <> 'missing' AND quantity_consumed IS NOT NULL AND quantity_consumed >= 0)",
            name=op.f("ck_consumption_records_quantity_matches_status"),
        ),
        sa.CheckConstraint(
            "data_status IN ('observed', 'imputed', 'missing')",
            name=op.f("ck_consumption_records_data_status_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["facility_id"],
            ["facilities.id"],
            name=op.f("fk_consumption_records_facility_id_facilities"),
        ),
        sa.ForeignKeyConstraint(
            ["medicine_id"],
            ["medicines.id"],
            name=op.f("fk_consumption_records_medicine_id_medicines"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_consumption_records")),
        sa.UniqueConstraint(
            "facility_id", "medicine_id", "consumption_date", name="uq_consumption_records_day"
        ),
    )
    op.create_table(
        "inventory_batches",
        sa.Column("facility_id", sa.Uuid(), nullable=False),
        sa.Column("medicine_id", sa.Uuid(), nullable=False),
        sa.Column("batch_number", sa.String(length=64), nullable=False),
        sa.Column("manufactured_on", sa.Date(), nullable=True),
        sa.Column("expires_on", sa.Date(), nullable=False),
        sa.Column("on_hand_quantity", sa.Integer(), nullable=False),
        sa.Column("reserved_quantity", sa.Integer(), server_default="0", nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("storage_condition_status", sa.String(length=64), nullable=True),
        sa.Column("source_reference", sa.String(length=64), nullable=True),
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
        sa.CheckConstraint(
            "status IN ('available', 'quarantined', 'recalled', 'damaged', 'blocked')",
            name=op.f("ck_inventory_batches_status_valid"),
        ),
        sa.CheckConstraint(
            "manufactured_on IS NULL OR manufactured_on < expires_on",
            name=op.f("ck_inventory_batches_manufactured_before_expiry"),
        ),
        sa.CheckConstraint(
            "on_hand_quantity >= 0", name=op.f("ck_inventory_batches_on_hand_nonneg")
        ),
        sa.CheckConstraint(
            "reserved_quantity >= 0 AND reserved_quantity <= on_hand_quantity",
            name=op.f("ck_inventory_batches_reserved_within_on_hand"),
        ),
        sa.ForeignKeyConstraint(
            ["facility_id"],
            ["facilities.id"],
            name=op.f("fk_inventory_batches_facility_id_facilities"),
        ),
        sa.ForeignKeyConstraint(
            ["medicine_id"],
            ["medicines.id"],
            name=op.f("fk_inventory_batches_medicine_id_medicines"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inventory_batches")),
        sa.UniqueConstraint(
            "facility_id", "medicine_id", "batch_number", name="uq_inventory_batches_identity"
        ),
    )
    op.create_index(
        op.f("ix_inventory_batches_expires_on"), "inventory_batches", ["expires_on"], unique=False
    )
    op.create_index(
        "ix_inventory_batches_facility_medicine",
        "inventory_batches",
        ["facility_id", "medicine_id"],
        unique=False,
    )
    op.create_table(
        "supplier_lead_times",
        sa.Column("supplier_id", sa.Uuid(), nullable=False),
        sa.Column("facility_id", sa.Uuid(), nullable=False),
        sa.Column("medicine_id", sa.Uuid(), nullable=False),
        sa.Column("lead_time_days", sa.Integer(), nullable=False),
        sa.Column("minimum_order_quantity", sa.Integer(), nullable=True),
        sa.Column("pack_size", sa.Integer(), nullable=True),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date(), nullable=True),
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
        sa.CheckConstraint(
            "effective_to IS NULL OR effective_to >= effective_from",
            name=op.f("ck_supplier_lead_times_effective_range"),
        ),
        sa.CheckConstraint(
            "lead_time_days > 0", name=op.f("ck_supplier_lead_times_lead_time_positive")
        ),
        sa.CheckConstraint(
            "minimum_order_quantity IS NULL OR minimum_order_quantity >= 0",
            name=op.f("ck_supplier_lead_times_moq_nonneg"),
        ),
        sa.CheckConstraint(
            "pack_size IS NULL OR pack_size > 0",
            name=op.f("ck_supplier_lead_times_pack_size_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["facility_id"],
            ["facilities.id"],
            name=op.f("fk_supplier_lead_times_facility_id_facilities"),
        ),
        sa.ForeignKeyConstraint(
            ["medicine_id"],
            ["medicines.id"],
            name=op.f("fk_supplier_lead_times_medicine_id_medicines"),
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["suppliers.id"],
            name=op.f("fk_supplier_lead_times_supplier_id_suppliers"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_supplier_lead_times")),
        sa.UniqueConstraint(
            "supplier_id",
            "facility_id",
            "medicine_id",
            "effective_from",
            name="uq_supplier_lead_times_option",
        ),
    )
    op.create_index(
        op.f("ix_supplier_lead_times_facility_id"),
        "supplier_lead_times",
        ["facility_id"],
        unique=False,
    )
    op.create_table(
        "transport_routes",
        sa.Column("from_facility_id", sa.Uuid(), nullable=False),
        sa.Column("to_facility_id", sa.Uuid(), nullable=False),
        sa.Column("transit_days", sa.Integer(), nullable=False),
        sa.Column("distance_km", sa.Numeric(precision=7, scale=1), nullable=True),
        sa.Column("cold_chain_capable", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), server_default=sa.text("true"), nullable=False),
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
        sa.CheckConstraint(
            "status IN ('available', 'unavailable')", name=op.f("ck_transport_routes_status_valid")
        ),
        sa.CheckConstraint(
            "distance_km IS NULL OR distance_km >= 0",
            name=op.f("ck_transport_routes_distance_nonneg"),
        ),
        sa.CheckConstraint(
            "from_facility_id <> to_facility_id",
            name=op.f("ck_transport_routes_distinct_endpoints"),
        ),
        sa.CheckConstraint(
            "transit_days >= 0", name=op.f("ck_transport_routes_transit_days_nonneg")
        ),
        sa.ForeignKeyConstraint(
            ["from_facility_id"],
            ["facilities.id"],
            name=op.f("fk_transport_routes_from_facility_id_facilities"),
        ),
        sa.ForeignKeyConstraint(
            ["to_facility_id"],
            ["facilities.id"],
            name=op.f("fk_transport_routes_to_facility_id_facilities"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_transport_routes")),
        sa.UniqueConstraint("from_facility_id", "to_facility_id", name="uq_transport_routes_pair"),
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
    op.create_table(
        "audit_logs",
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("entity_id", sa.Uuid(), nullable=True),
        sa.Column("before_state", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("after_state", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"], ["users.id"], name=op.f("fk_audit_logs_actor_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_logs")),
    )
    op.create_index("ix_audit_logs_created", "audit_logs", ["created_at"], unique=False)
    op.create_index(
        "ix_audit_logs_entity",
        "audit_logs",
        ["entity_type", "entity_id", "created_at"],
        unique=False,
    )
    op.create_table(
        "inventory_movements",
        sa.Column("inventory_batch_id", sa.Uuid(), nullable=False),
        sa.Column("movement_type", sa.String(length=32), nullable=False),
        sa.Column("quantity_delta", sa.Integer(), nullable=False),
        sa.Column("reference_type", sa.String(length=32), nullable=True),
        sa.Column("reference_id", sa.Uuid(), nullable=True),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("business_date", sa.Date(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "movement_type IN ('opening_balance', 'consumption', 'transfer_dispatch', 'transfer_receipt', 'procurement_receipt', 'stock_correction', 'expiry_write_off')",
            name=op.f("ck_inventory_movements_movement_type_valid"),
        ),
        sa.CheckConstraint(
            "quantity_delta <> 0 OR movement_type = 'opening_balance'",
            name=op.f("ck_inventory_movements_delta_nonzero"),
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"], ["users.id"], name=op.f("fk_inventory_movements_actor_user_id_users")
        ),
        sa.ForeignKeyConstraint(
            ["inventory_batch_id"],
            ["inventory_batches.id"],
            name=op.f("fk_inventory_movements_inventory_batch_id_inventory_batches"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inventory_movements")),
    )
    op.create_index(
        "ix_inventory_movements_batch_created",
        "inventory_movements",
        ["inventory_batch_id", "created_at"],
        unique=False,
    )
    op.create_table(
        "procurement_proposals",
        sa.Column("proposal_code", sa.String(length=32), nullable=False),
        sa.Column("facility_id", sa.Uuid(), nullable=False),
        sa.Column("medicine_id", sa.Uuid(), nullable=False),
        sa.Column("requested_quantity", sa.Integer(), nullable=False),
        sa.Column("recommended_quantity", sa.Integer(), nullable=True),
        sa.Column("supplier_id", sa.Uuid(), nullable=True),
        sa.Column("estimated_lead_time_days", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("reason_summary", sa.Text(), nullable=False),
        sa.Column(
            "evidence",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("status_reason", sa.Text(), nullable=True),
        sa.Column("algorithm_version", sa.String(length=48), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint(
            "status IN ('proposed', 'approved', 'rejected', 'cancelled', 'ordered_simulated', 'received_simulated')",
            name=op.f("ck_procurement_proposals_status_valid"),
        ),
        sa.CheckConstraint(
            "estimated_lead_time_days IS NULL OR estimated_lead_time_days > 0",
            name=op.f("ck_procurement_proposals_lead_time_positive"),
        ),
        sa.CheckConstraint(
            "recommended_quantity IS NULL OR recommended_quantity >= 0",
            name=op.f("ck_procurement_proposals_recommended_nonneg"),
        ),
        sa.CheckConstraint(
            "requested_quantity > 0", name=op.f("ck_procurement_proposals_requested_positive")
        ),
        sa.CheckConstraint(
            "reviewed_by IS NULL OR reviewed_by <> created_by",
            name=op.f("ck_procurement_proposals_separation_of_duties"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_procurement_proposals_created_by_users")
        ),
        sa.ForeignKeyConstraint(
            ["facility_id"],
            ["facilities.id"],
            name=op.f("fk_procurement_proposals_facility_id_facilities"),
        ),
        sa.ForeignKeyConstraint(
            ["medicine_id"],
            ["medicines.id"],
            name=op.f("fk_procurement_proposals_medicine_id_medicines"),
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"], ["users.id"], name=op.f("fk_procurement_proposals_reviewed_by_users")
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["suppliers.id"],
            name=op.f("fk_procurement_proposals_supplier_id_suppliers"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_procurement_proposals")),
        sa.UniqueConstraint("proposal_code", name=op.f("uq_procurement_proposals_proposal_code")),
    )
    op.create_index(
        "ix_procurement_proposals_status_created",
        "procurement_proposals",
        ["status", "created_at"],
        unique=False,
    )
    op.create_table(
        "scenario_runs",
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("scenario_type", sa.String(length=32), nullable=False),
        sa.Column("input_parameters", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("baseline_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("snapshot_sha256", sa.String(length=64), nullable=False),
        sa.Column("simulation_results", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("algorithm_version", sa.String(length=48), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "scenario_type IN ('demand_surge', 'supplier_delay', 'facility_outage', 'batch_recall', 'route_disruption')",
            name=op.f("ck_scenario_runs_scenario_type_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_scenario_runs_created_by_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scenario_runs")),
    )
    op.create_table(
        "transfer_proposals",
        sa.Column("proposal_code", sa.String(length=32), nullable=False),
        sa.Column("donor_facility_id", sa.Uuid(), nullable=False),
        sa.Column("recipient_facility_id", sa.Uuid(), nullable=False),
        sa.Column("medicine_id", sa.Uuid(), nullable=False),
        sa.Column("route_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("proposed_quantity", sa.Integer(), nullable=False),
        sa.Column("estimated_transport_days", sa.Integer(), nullable=False),
        sa.Column("proposed_arrival_date", sa.Date(), nullable=False),
        sa.Column("expected_arrival_date", sa.Date(), nullable=True),
        sa.Column("decision_summary", sa.Text(), nullable=False),
        sa.Column(
            "evidence",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("status_reason", sa.Text(), nullable=True),
        sa.Column("algorithm_version", sa.String(length=48), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint(
            "status IN ('draft', 'proposed', 'approved', 'rejected', 'cancelled', 'dispatched_simulated', 'received_simulated')",
            name=op.f("ck_transfer_proposals_status_valid"),
        ),
        sa.CheckConstraint(
            "donor_facility_id <> recipient_facility_id",
            name=op.f("ck_transfer_proposals_distinct_facilities"),
        ),
        sa.CheckConstraint(
            "estimated_transport_days >= 0",
            name=op.f("ck_transfer_proposals_transport_days_nonneg"),
        ),
        sa.CheckConstraint(
            "proposed_quantity > 0", name=op.f("ck_transfer_proposals_quantity_positive")
        ),
        sa.CheckConstraint(
            "reviewed_by IS NULL OR reviewed_by <> created_by",
            name=op.f("ck_transfer_proposals_separation_of_duties"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_transfer_proposals_created_by_users")
        ),
        sa.ForeignKeyConstraint(
            ["donor_facility_id"],
            ["facilities.id"],
            name=op.f("fk_transfer_proposals_donor_facility_id_facilities"),
        ),
        sa.ForeignKeyConstraint(
            ["medicine_id"],
            ["medicines.id"],
            name=op.f("fk_transfer_proposals_medicine_id_medicines"),
        ),
        sa.ForeignKeyConstraint(
            ["recipient_facility_id"],
            ["facilities.id"],
            name=op.f("fk_transfer_proposals_recipient_facility_id_facilities"),
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"], ["users.id"], name=op.f("fk_transfer_proposals_reviewed_by_users")
        ),
        sa.ForeignKeyConstraint(
            ["route_id"],
            ["transport_routes.id"],
            name=op.f("fk_transfer_proposals_route_id_transport_routes"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_transfer_proposals")),
        sa.UniqueConstraint("proposal_code", name=op.f("uq_transfer_proposals_proposal_code")),
    )
    op.create_index(
        "ix_transfer_proposals_status_created",
        "transfer_proposals",
        ["status", "created_at"],
        unique=False,
    )
    op.create_table(
        "incoming_shipments",
        sa.Column("supplier_id", sa.Uuid(), nullable=False),
        sa.Column("facility_id", sa.Uuid(), nullable=False),
        sa.Column("medicine_id", sa.Uuid(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("expected_arrival_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("reference_code", sa.String(length=32), nullable=False),
        sa.Column("procurement_proposal_id", sa.Uuid(), nullable=True),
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
        sa.CheckConstraint(
            "status IN ('planned', 'confirmed', 'delayed', 'received', 'cancelled')",
            name=op.f("ck_incoming_shipments_status_valid"),
        ),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_incoming_shipments_quantity_positive")),
        sa.ForeignKeyConstraint(
            ["facility_id"],
            ["facilities.id"],
            name=op.f("fk_incoming_shipments_facility_id_facilities"),
        ),
        sa.ForeignKeyConstraint(
            ["medicine_id"],
            ["medicines.id"],
            name=op.f("fk_incoming_shipments_medicine_id_medicines"),
        ),
        sa.ForeignKeyConstraint(
            ["procurement_proposal_id"],
            ["procurement_proposals.id"],
            name=op.f("fk_incoming_shipments_procurement_proposal_id_procurement_proposals"),
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["suppliers.id"],
            name=op.f("fk_incoming_shipments_supplier_id_suppliers"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_incoming_shipments")),
        sa.UniqueConstraint("reference_code", name=op.f("uq_incoming_shipments_reference_code")),
    )
    op.create_index(
        "ix_incoming_shipments_lookup",
        "incoming_shipments",
        ["facility_id", "medicine_id", "expected_arrival_date", "status"],
        unique=False,
    )
    op.create_table(
        "stock_reservations",
        sa.Column("inventory_batch_id", sa.Uuid(), nullable=False),
        sa.Column("transfer_proposal_id", sa.Uuid(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(status = 'active') = (released_at IS NULL)",
            name=op.f("ck_stock_reservations_released_at_matches_status"),
        ),
        sa.CheckConstraint(
            "status IN ('active', 'released', 'consumed')",
            name=op.f("ck_stock_reservations_status_valid"),
        ),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_stock_reservations_quantity_positive")),
        sa.ForeignKeyConstraint(
            ["inventory_batch_id"],
            ["inventory_batches.id"],
            name=op.f("fk_stock_reservations_inventory_batch_id_inventory_batches"),
        ),
        sa.ForeignKeyConstraint(
            ["transfer_proposal_id"],
            ["transfer_proposals.id"],
            name=op.f("fk_stock_reservations_transfer_proposal_id_transfer_proposals"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_stock_reservations")),
    )
    op.create_index(
        "ix_stock_reservations_batch", "stock_reservations", ["inventory_batch_id"], unique=False
    )
    op.create_index(
        "uq_stock_reservations_active",
        "stock_reservations",
        ["transfer_proposal_id", "inventory_batch_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_table(
        "transfer_items",
        sa.Column("transfer_proposal_id", sa.Uuid(), nullable=False),
        sa.Column("inventory_batch_id", sa.Uuid(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("expiry_date_at_proposal", sa.Date(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_transfer_items_quantity_positive")),
        sa.ForeignKeyConstraint(
            ["inventory_batch_id"],
            ["inventory_batches.id"],
            name=op.f("fk_transfer_items_inventory_batch_id_inventory_batches"),
        ),
        sa.ForeignKeyConstraint(
            ["transfer_proposal_id"],
            ["transfer_proposals.id"],
            name=op.f("fk_transfer_items_transfer_proposal_id_transfer_proposals"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_transfer_items")),
        sa.UniqueConstraint(
            "transfer_proposal_id", "inventory_batch_id", name="uq_transfer_items_batch"
        ),
    )
    op.execute(AUDIT_GUARD_FUNCTION)
    op.execute(AUDIT_GUARD_TRIGGER)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS audit_logs_append_only ON audit_logs")
    op.execute("DROP FUNCTION IF EXISTS audit_logs_append_only()")
    op.drop_table("transfer_items")
    op.drop_index(
        "uq_stock_reservations_active",
        table_name="stock_reservations",
        postgresql_where=sa.text("status = 'active'"),
    )
    op.drop_index("ix_stock_reservations_batch", table_name="stock_reservations")
    op.drop_table("stock_reservations")
    op.drop_index("ix_incoming_shipments_lookup", table_name="incoming_shipments")
    op.drop_table("incoming_shipments")
    op.drop_index("ix_transfer_proposals_status_created", table_name="transfer_proposals")
    op.drop_table("transfer_proposals")
    op.drop_table("scenario_runs")
    op.drop_index("ix_procurement_proposals_status_created", table_name="procurement_proposals")
    op.drop_table("procurement_proposals")
    op.drop_index("ix_inventory_movements_batch_created", table_name="inventory_movements")
    op.drop_table("inventory_movements")
    op.drop_index("ix_audit_logs_entity", table_name="audit_logs")
    op.drop_index("ix_audit_logs_created", table_name="audit_logs")
    op.drop_table("audit_logs")
    op.drop_table("users")
    op.drop_table("transport_routes")
    op.drop_index(op.f("ix_supplier_lead_times_facility_id"), table_name="supplier_lead_times")
    op.drop_table("supplier_lead_times")
    op.drop_index("ix_inventory_batches_facility_medicine", table_name="inventory_batches")
    op.drop_index(op.f("ix_inventory_batches_expires_on"), table_name="inventory_batches")
    op.drop_table("inventory_batches")
    op.drop_table("consumption_records")
    op.drop_table("suppliers")
    op.drop_table("roles")
    op.drop_table("medicines")
    op.drop_table("facilities")
