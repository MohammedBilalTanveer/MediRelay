"""Identity, role/scope assignments and opaque server-side sessions."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models._common import Timestamps, UuidPrimaryKey


class AccountStatus(StrEnum):
    """`users.status` values (mirrors the `user_status_valid` check constraint)."""

    PENDING_APPROVAL = "pending_approval"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    DEACTIVATED = "deactivated"


class MembershipStatus(StrEnum):
    """`user_facility_memberships.status` values (`membership_status_valid`)."""

    ACTIVE = "active"
    REVOKED = "revoked"


class OrganizationStatus(StrEnum):
    """`organizations.status` values (`organization_status_valid`)."""

    ACTIVE = "active"
    SUSPENDED = "suspended"


class Organization(UuidPrimaryKey, Timestamps, Base):
    __tablename__ = "organizations"
    __table_args__ = (
        UniqueConstraint("code", name="uq_organizations_code"),
        CheckConstraint("status IN ('active', 'suspended')", name="organization_status_valid"),
    )

    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")


class User(UuidPrimaryKey, Timestamps, Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        CheckConstraint(
            "status IN ('pending_approval', 'active', 'suspended', 'deactivated')",
            name="user_status_valid",
        ),
        CheckConstraint("email = lower(email)", name="ck_users_email_normalized"),
    )

    email: Mapped[str] = mapped_column(String(254), nullable=False)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    must_change_password: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Role(UuidPrimaryKey, Base):
    __tablename__ = "roles"
    __table_args__ = (UniqueConstraint("code", name="uq_roles_code"),)

    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)


class Permission(UuidPrimaryKey, Base):
    __tablename__ = "permissions"
    __table_args__ = (UniqueConstraint("code", name="uq_permissions_code"),)

    code: Mapped[str] = mapped_column(String(100), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)


class RolePermission(UuidPrimaryKey, Base):
    __tablename__ = "role_permissions"
    __table_args__ = (UniqueConstraint("role_id", "permission_id", name="uq_role_permissions"),)

    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roles.id"), nullable=False)
    permission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("permissions.id"), nullable=False)


class UserFacilityMembership(UuidPrimaryKey, Timestamps, Base):
    __tablename__ = "user_facility_memberships"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "organization_id",
            "facility_id",
            name="uq_user_facility_membership",
        ),
        CheckConstraint(
            "status IN ('active', 'revoked')",
            name="membership_status_valid",
        ),
        Index("ix_membership_user_org", "user_id", "organization_id"),
        Index("ix_membership_facility", "facility_id"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id"), nullable=False
    )
    facility_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("facilities.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UserRoleAssignment(UuidPrimaryKey, Timestamps, Base):
    __tablename__ = "user_role_assignments"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "role_id",
            "organization_id",
            "facility_id",
            name="uq_user_role_assignment",
        ),
        Index("ix_role_assignment_user", "user_id"),
        Index("ix_role_assignment_scope", "organization_id", "facility_id"),
        Index(
            "uq_user_role_assignments_active_user",
            "user_id",
            unique=True,
            postgresql_where=text("revoked_at IS NULL"),
            sqlite_where=text("revoked_at IS NULL"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roles.id"), nullable=False)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizations.id"))
    facility_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("facilities.id"))
    assigned_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Session(UuidPrimaryKey, Timestamps, Base):
    __tablename__ = "sessions"
    __table_args__ = (
        UniqueConstraint("hashed_session_id", name="uq_sessions_hashed_id"),
        CheckConstraint(
            "idle_expires_at > created_at",
            name="session_idle_expiry_valid",
        ),
        CheckConstraint(
            "absolute_expires_at >= idle_expires_at",
            name="session_absolute_expiry_valid",
        ),
        Index("ix_sessions_user", "user_id"),
        Index("ix_sessions_expiry", "idle_expires_at", "absolute_expires_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    hashed_session_id: Mapped[str] = mapped_column(String(64), nullable=False)
    hashed_csrf_token: Mapped[str] = mapped_column(String(64), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    idle_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    absolute_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ip_metadata: Mapped[str | None] = mapped_column(String(128))
    user_agent_summary: Mapped[str | None] = mapped_column(String(255))
