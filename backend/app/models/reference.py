"""Reference data: roles, users, facilities, medicines, suppliers, lead times, routes."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.algorithms.enums import (
    FacilityStatus,
    FacilityType,
    Role,
    RouteStatus,
    StorageRequirement,
    SupplierStatus,
)
from app.db.base import Base
from app.models._common import Timestamps, UuidPrimaryKey, enum_check


class RoleRecord(UuidPrimaryKey, Base):
    __tablename__ = "roles"
    __table_args__ = (enum_check("code", Role),)

    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)


class Facility(UuidPrimaryKey, Timestamps, Base):
    __tablename__ = "facilities"
    __table_args__ = (
        enum_check("facility_type", FacilityType),
        enum_check("status", FacilityStatus),
        CheckConstraint("priority_tier BETWEEN 1 AND 3", name="priority_tier_range"),
        CheckConstraint("latitude BETWEEN -90 AND 90", name="latitude_range"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="longitude_range"),
    )

    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    facility_type: Mapped[str] = mapped_column(String(32), nullable=False)
    region: Mapped[str] = mapped_column(String(80), nullable=False)
    latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    priority_tier: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    has_cold_chain_storage: Mapped[bool] = mapped_column(Boolean, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)


class User(UuidPrimaryKey, Timestamps, Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("email = lower(email)", name="email_lowercase"),)

    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roles.id"), nullable=False)
    facility_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("facilities.id"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())

    role: Mapped[RoleRecord] = relationship(lazy="joined")
    facility: Mapped[Facility | None] = relationship(lazy="joined")


class Medicine(UuidPrimaryKey, Timestamps, Base):
    __tablename__ = "medicines"
    __table_args__ = (
        enum_check("storage_requirement", StorageRequirement),
        CheckConstraint(
            "units_per_pack IS NULL OR units_per_pack > 0", name="units_per_pack_positive"
        ),
    )

    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    active_ingredient: Mapped[str] = mapped_column(String(160), nullable=False)
    strength: Mapped[str] = mapped_column(String(64), nullable=False)
    dosage_form: Mapped[str] = mapped_column(String(64), nullable=False)
    route: Mapped[str] = mapped_column(String(32), nullable=False)
    base_unit: Mapped[str] = mapped_column(String(32), nullable=False)
    units_per_pack: Mapped[int | None] = mapped_column(Integer)
    storage_requirement: Mapped[str] = mapped_column(String(32), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())


class Supplier(UuidPrimaryKey, Timestamps, Base):
    __tablename__ = "suppliers"
    __table_args__ = (enum_check("status", SupplierStatus),)

    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)


class SupplierLeadTime(UuidPrimaryKey, Timestamps, Base):
    __tablename__ = "supplier_lead_times"
    __table_args__ = (
        UniqueConstraint(
            "supplier_id",
            "facility_id",
            "medicine_id",
            "effective_from",
            name="uq_supplier_lead_times_option",
        ),
        CheckConstraint("lead_time_days > 0", name="lead_time_positive"),
        CheckConstraint(
            "minimum_order_quantity IS NULL OR minimum_order_quantity >= 0", name="moq_nonneg"
        ),
        CheckConstraint("pack_size IS NULL OR pack_size > 0", name="pack_size_positive"),
        CheckConstraint(
            "effective_to IS NULL OR effective_to >= effective_from", name="effective_range"
        ),
    )

    supplier_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("suppliers.id"), nullable=False)
    facility_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("facilities.id"), nullable=False, index=True
    )
    medicine_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("medicines.id"), nullable=False)
    lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False)
    minimum_order_quantity: Mapped[int | None] = mapped_column(Integer)
    pack_size: Mapped[int | None] = mapped_column(Integer)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date)

    supplier: Mapped[Supplier] = relationship(lazy="joined")


class TransportRoute(UuidPrimaryKey, Timestamps, Base):
    __tablename__ = "transport_routes"
    __table_args__ = (
        UniqueConstraint("from_facility_id", "to_facility_id", name="uq_transport_routes_pair"),
        CheckConstraint("from_facility_id <> to_facility_id", name="distinct_endpoints"),
        CheckConstraint("transit_days >= 0", name="transit_days_nonneg"),
        CheckConstraint("distance_km IS NULL OR distance_km >= 0", name="distance_nonneg"),
        enum_check("status", RouteStatus),
    )

    from_facility_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("facilities.id"), nullable=False)
    to_facility_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("facilities.id"), nullable=False)
    transit_days: Mapped[int] = mapped_column(Integer, nullable=False)
    distance_km: Mapped[Decimal | None] = mapped_column(Numeric(7, 1))
    cold_chain_capable: Mapped[bool] = mapped_column(Boolean, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())
