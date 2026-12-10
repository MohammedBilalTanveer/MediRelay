/**
 * Pure helpers for the User administration page: request bodies, capability flags and display
 * formatting. The backend re-validates every rule here (API_CONTRACT §3.2a); these only shape the
 * UI so administrators are not offered actions the API would refuse.
 */
import type {
  AdminAccessOptions,
  AdminReason,
  AdminRoleAssignment,
  AdminUser,
} from '../../lib/api/adminUsers';

export const USER_STATUSES = [
  ['all', 'All accounts'],
  ['pending_approval', 'Pending approval'],
  ['active', 'Active'],
  ['suspended', 'Suspended'],
  ['deactivated', 'Deactivated'],
] as const;

export const ADMIN_PAGE_SIZE = 50;
export const SYSTEM_ADMIN_ROLE = 'system_admin';
export const ORGANIZATION_ADMIN_ROLE = 'organization_admin';

export type ScopeType = 'organization' | 'facility';
export type AdminFacility = AdminAccessOptions['facilities'][number];

/** Editable role assignment for the selected account. */
export interface AccessDraft {
  roleCode: string;
  organizationId: string;
  scopeType: ScopeType;
  facilityId: string;
  facilityIds: string[];
}

export interface AdminCapabilities {
  approve: boolean;
  assignRole: boolean;
  suspend: boolean;
  deactivate: boolean;
  resetPassword: boolean;
  assignMembership: boolean;
}

export function formatDate(value: string | null): string {
  if (!value) return 'Never';
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(value));
}

export function statusLabel(status: string): string {
  return status.replaceAll('_', ' ');
}

export function totalPages(total: number): number {
  return Math.max(1, Math.ceil(total / ADMIN_PAGE_SIZE));
}

/** Pending and suspended accounts are (re)activated; active accounts have their role changed. */
export function isActivation(user: AdminUser): boolean {
  return user.status === 'pending_approval' || user.status === 'suspended';
}

export function capabilitiesFrom(permissions: readonly string[]): AdminCapabilities {
  return {
    approve: permissions.includes('user.approve'),
    assignRole: permissions.includes('user.role.assign'),
    suspend: permissions.includes('user.suspend'),
    deactivate: permissions.includes('user.deactivate'),
    resetPassword: permissions.includes('user.password.reset'),
    assignMembership: permissions.includes('user.membership.assign'),
  };
}

export function canSubmitAccess(user: AdminUser, capabilities: AdminCapabilities): boolean {
  return isActivation(user) ? capabilities.approve : capabilities.assignRole;
}

export function canManageAccess(
  user: AdminUser,
  actorId: string,
  capabilities: AdminCapabilities,
): boolean {
  return user.id !== actorId && canSubmitAccess(user, capabilities);
}

export function draftFromUser(user: AdminUser): AccessDraft {
  return {
    roleCode: user.role_code ?? '',
    organizationId: user.role_organization_id ?? user.organization_ids[0] ?? '',
    scopeType: user.role_facility_id ? 'facility' : 'organization',
    facilityId: user.role_facility_id ?? '',
    facilityIds: user.facility_ids,
  };
}

/** The request body for activation or a role change; global and organization roles drop facilities. */
export function roleAssignmentBody(draft: AccessDraft, reason: AdminReason): AdminRoleAssignment {
  const global = draft.roleCode === SYSTEM_ADMIN_ROLE;
  const organizationWide =
    global || draft.roleCode === ORGANIZATION_ADMIN_ROLE || draft.scopeType === 'organization';
  return {
    ...reason,
    role_code: draft.roleCode,
    organization_id: global || draft.scopeType === 'facility' ? null : draft.organizationId || null,
    facility_id: organizationWide ? null : draft.facilityId || null,
    facility_ids: organizationWide ? [] : draft.facilityIds,
  };
}

export function facilitiesInOrganization(
  facilities: readonly AdminFacility[],
  organizationId: string,
): AdminFacility[] {
  return facilities.filter((facility) => facility.organization_id === organizationId);
}

/** Facilities in the user's organizations that are not yet memberships. */
export function membershipCandidates(
  user: AdminUser,
  facilities: readonly AdminFacility[],
): AdminFacility[] {
  return facilities.filter(
    (facility) =>
      user.organization_ids.includes(facility.organization_id) &&
      !user.facility_ids.includes(facility.id),
  );
}

export function facilityScopeSummary(user: AdminUser): string {
  if (user.facility_ids.length > 0) return user.facility_ids.join(', ');
  return user.role_organization_id
    ? 'All facilities in assigned organization'
    : 'No facility scope';
}
