"""Human-approved workflows: transfers, reservations, procurement; audit log; scenario runs."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.algorithms.enums import (
    ActorType,
    CreatedSource,
    ProcurementStatus,
    ReservationStatus,
    ScenarioEventType,
    TransferStatus,
)
from app.db.base import Base
from app.models._common import CreatedAt, Timestamps, UuidPrimaryKey, enum_check


class TransferProposal(UuidPrimaryKey, Timestamps, Base):
    """Transfer between facilities; state machine T1, simulated approval (D-044)."""

    __tablename__ = "transfer_proposals"
    __table_args__ = (
        enum_check("status", TransferStatus),
        CheckConstraint("donor_facility_id <> recipient_facility_id", name="distinct_facilities"),
        CheckConstraint("proposed_quantity > 0", name="quantity_positive"),
        CheckConstraint("estimated_transport_days >= 0", name="transport_days_nonneg"),
        enum_check("created_source", CreatedSource),
        Index("ix_transfer_proposals_status_created", "status", "created_at"),
    )

    proposal_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    donor_facility_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("facilities.id"), nullable=False
    )
    recipient_facility_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("facilities.id"), nullable=False
    )
    medicine_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("medicines.id"), nullable=False)
    route_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("transport_routes.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    proposed_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_transport_days: Mapped[int] = mapped_column(Integer, nullable=False)
    proposed_arrival_date: Mapped[date] = mapped_column(Date, nullable=False)
    expected_arrival_date: Mapped[date | None] = mapped_column(Date)
    decision_summary: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    notes: Mapped[str | None] = mapped_column(Text)
    status_reason: Mapped[str | None] = mapped_column(Text)
    algorithm_version: Mapped[str] = mapped_column(String(48), nullable=False)
    created_source: Mapped[str] = mapped_column(String(32), nullable=False)
    # The label is display-only; the user ID is the authoritative simulated attribution.
    reviewed_by_label: Mapped[str | None] = mapped_column(String(64))
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        "created_by", ForeignKey("users.id")
    )
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        "reviewed_by", ForeignKey("users.id")
    )
    dispatched_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    received_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    items: Mapped[list[TransferItem]] = relationship(
        back_populates="proposal", order_by="TransferItem.inventory_batch_id"
    )


class TransferItem(UuidPrimaryKey, Base):
    __tablename__ = "transfer_items"
    __table_args__ = (
        UniqueConstraint(
            "transfer_proposal_id", "inventory_batch_id", name="uq_transfer_items_batch"
        ),
        CheckConstraint("quantity > 0", name="quantity_positive"),
    )

    transfer_proposal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transfer_proposals.id"), nullable=False
    )
    inventory_batch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("inventory_batches.id"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    expiry_date_at_proposal: Mapped[date] = mapped_column(Date, nullable=False)

    proposal: Mapped[TransferProposal] = relationship(back_populates="items")


class StockReservation(UuidPrimaryKey, CreatedAt, Base):
    """Outgoing commitment of an approved transfer; batch.reserved = sum(active) (T8)."""

    __tablename__ = "stock_reservations"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        enum_check("status", ReservationStatus),
        CheckConstraint(
            "(status = 'active') = (released_at IS NULL)", name="released_at_matches_status"
        ),
        Index(
            "uq_stock_reservations_active",
            "transfer_proposal_id",
            "inventory_batch_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
        Index("ix_stock_reservations_batch", "inventory_batch_id"),
    )

    inventory_batch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("inventory_batches.id"), nullable=False
    )
    transfer_proposal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transfer_proposals.id"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ProcurementProposal(UuidPrimaryKey, Timestamps, Base):
    """Procurement request; state machine PW1, simulated approval (D-044)."""

    __tablename__ = "procurement_proposals"
    __table_args__ = (
        enum_check("status", ProcurementStatus),
        CheckConstraint("requested_quantity > 0", name="requested_positive"),
        CheckConstraint(
            "recommended_quantity IS NULL OR recommended_quantity >= 0",
            name="recommended_nonneg",
        ),
        CheckConstraint(
            "estimated_lead_time_days IS NULL OR estimated_lead_time_days > 0",
            name="lead_time_positive",
        ),
        enum_check("created_source", CreatedSource),
        Index("ix_procurement_proposals_status_created", "status", "created_at"),
    )

    proposal_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    facility_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("facilities.id"), nullable=False)
    medicine_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("medicines.id"), nullable=False)
    requested_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    recommended_quantity: Mapped[int | None] = mapped_column(Integer)
    supplier_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("suppliers.id"))
    estimated_lead_time_days: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    reason_summary: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    status_reason: Mapped[str | None] = mapped_column(Text)
    algorithm_version: Mapped[str] = mapped_column(String(48), nullable=False)
    created_source: Mapped[str] = mapped_column(String(32), nullable=False)
    # The label is display-only; the user ID is the authoritative simulated attribution.
    reviewed_by_label: Mapped[str | None] = mapped_column(String(64))
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        "created_by", ForeignKey("users.id")
    )
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        "reviewed_by", ForeignKey("users.id")
    )
    ordered_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    received_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditLog(UuidPrimaryKey, CreatedAt, Base):
    """Append-only (I5): a DB trigger rejects UPDATE and DELETE (migration 0002)."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_entity", "entity_type", "entity_id", "created_at"),
        Index("ix_audit_logs_created", "created_at"),
        enum_check("actor_type", ActorType),
    )

    actor_type: Mapped[str] = mapped_column(String(16), nullable=False)
    actor_label: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    actor_role_code: Mapped[str | None] = mapped_column(String(32))
    scope_organization_ids: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    scope_facility_ids: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    entity_id: Mapped[uuid.UUID | None] = mapped_column()
    before_state: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    after_state: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    reason: Mapped[str | None] = mapped_column(Text)


class ScenarioRun(UuidPrimaryKey, CreatedAt, Base):
    """Stored what-if run (SC5). Never linked to live inventory mutations."""

    __tablename__ = "scenario_runs"
    __table_args__ = (
        enum_check("scenario_type", ScenarioEventType),
        enum_check("created_source", CreatedSource),
    )

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    scenario_type: Mapped[str] = mapped_column(String(32), nullable=False)
    input_parameters: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    baseline_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    snapshot_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    simulation_results: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    algorithm_version: Mapped[str] = mapped_column(String(48), nullable=False)
    created_source: Mapped[str] = mapped_column(String(32), nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        "created_by", ForeignKey("users.id")
    )
