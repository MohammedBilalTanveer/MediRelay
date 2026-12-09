"""Inventory state and history: batches, movement ledger, consumption, inbound shipments."""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.algorithms.enums import (
    BatchStatus,
    ConsumptionDataStatus,
    MovementType,
    ShipmentStatus,
)
from app.db.base import Base
from app.models._common import CreatedAt, Timestamps, UuidPrimaryKey, enum_check


class InventoryBatch(UuidPrimaryKey, Timestamps, Base):
    """One batch of one medicine at one facility (B1-B6). `expires_on` is mandatory (B6)."""

    __tablename__ = "inventory_batches"
    __table_args__ = (
        UniqueConstraint(
            "facility_id", "medicine_id", "batch_number", name="uq_inventory_batches_identity"
        ),
        CheckConstraint("on_hand_quantity >= 0", name="on_hand_nonneg"),
        CheckConstraint(
            "reserved_quantity >= 0 AND reserved_quantity <= on_hand_quantity",
            name="reserved_within_on_hand",
        ),
        CheckConstraint(
            "manufactured_on IS NULL OR manufactured_on < expires_on",
            name="manufactured_before_expiry",
        ),
        enum_check("status", BatchStatus),
        Index("ix_inventory_batches_facility_medicine", "facility_id", "medicine_id"),
    )

    facility_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("facilities.id"), nullable=False)
    medicine_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("medicines.id"), nullable=False)
    batch_number: Mapped[str] = mapped_column(String(64), nullable=False)
    manufactured_on: Mapped[date | None] = mapped_column(Date)
    expires_on: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    on_hand_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    reserved_quantity: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    # Informational free text (e.g. "within_range"); no domain rule reads it (DECISIONS D-034).
    storage_condition_status: Mapped[str | None] = mapped_column(String(64))
    source_reference: Mapped[str | None] = mapped_column(String(64))


class InventoryMovement(UuidPrimaryKey, CreatedAt, Base):
    """Append-only ledger: batch on_hand = sum(quantity_delta) (I1, I2)."""

    __tablename__ = "inventory_movements"
    __table_args__ = (
        enum_check("movement_type", MovementType),
        CheckConstraint(
            "quantity_delta <> 0 OR movement_type = 'opening_balance'", name="delta_nonzero"
        ),
        Index("ix_inventory_movements_batch_created", "inventory_batch_id", "created_at"),
    )

    inventory_batch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("inventory_batches.id"), nullable=False
    )
    movement_type: Mapped[str] = mapped_column(String(32), nullable=False)
    quantity_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    reference_type: Mapped[str | None] = mapped_column(String(32))
    reference_id: Mapped[uuid.UUID | None] = mapped_column()
    actor_label: Mapped[str | None] = mapped_column(String(64))  # static demo label (D-044)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    business_date: Mapped[date] = mapped_column(Date, nullable=False)


class ConsumptionRecord(UuidPrimaryKey, CreatedAt, Base):
    """Daily consumption; one row per (facility, medicine, date) (F2, F4)."""

    __tablename__ = "consumption_records"
    __table_args__ = (
        UniqueConstraint(
            "facility_id", "medicine_id", "consumption_date", name="uq_consumption_records_day"
        ),
        enum_check("data_status", ConsumptionDataStatus),
        CheckConstraint(
            "(data_status = 'missing' AND quantity_consumed IS NULL) OR "
            "(data_status <> 'missing' AND quantity_consumed IS NOT NULL "
            "AND quantity_consumed >= 0)",
            name="quantity_matches_status",
        ),
    )

    facility_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("facilities.id"), nullable=False)
    medicine_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("medicines.id"), nullable=False)
    consumption_date: Mapped[date] = mapped_column(Date, nullable=False)
    quantity_consumed: Mapped[int | None] = mapped_column(Integer)
    data_status: Mapped[str] = mapped_column(String(16), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)


class IncomingShipment(UuidPrimaryKey, Timestamps, Base):
    """Supplier inbound. Only `confirmed`/`delayed` with a current date count (Q9, Q12)."""

    __tablename__ = "incoming_shipments"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        enum_check("status", ShipmentStatus),
        Index(
            "ix_incoming_shipments_lookup",
            "facility_id",
            "medicine_id",
            "expected_arrival_date",
            "status",
        ),
    )

    supplier_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("suppliers.id"), nullable=False)
    facility_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("facilities.id"), nullable=False)
    medicine_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("medicines.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    expected_arrival_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    reference_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    procurement_proposal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("procurement_proposals.id")
    )
