import { describe, expect, it } from 'vitest';

import type { AdminUser } from '../../lib/api/adminUsers';
import {
  canManageAccess,
  capabilitiesFrom,
  draftFromUser,
  facilityScopeSummary,
  isActivation,
  membershipCandidates,
  roleAssignmentBody,
  totalPages,
  type AccessDraft,
} from './adminAccess';
import { statusAfter } from './adminActions';

const user: AdminUser = {
  id: 'user-1',
  email: 'user@example.org',
  display_name: 'User',
  status: 'active',
  must_change_password: false,
  last_login_at: null,
  created_at: '2026-12-01T10:00:00Z',
  role_code: 'requester',
  role_organization_id: null,
  role_facility_id: 'facility-a',
  organization_ids: ['org-1'],
  facility_ids: ['facility-a', 'facility-b'],
};

const draft: AccessDraft = {
  roleCode: 'requester',
  organizationId: 'org-1',
  scopeType: 'facility',
  facilityId: 'facility-a',
  facilityIds: ['facility-a', 'facility-b'],
};
const reason = { reason: 'Access review' };

describe('roleAssignmentBody', () => {
  it('sends facility scope without an organization for facility roles', () => {
    expect(roleAssignmentBody(draft, reason)).toEqual({
      reason: 'Access review',
      role_code: 'requester',
      organization_id: null,
      facility_id: 'facility-a',
      facility_ids: ['facility-a', 'facility-b'],
    });
  });

  it('drops facilities for organization-wide scope and organization administrators', () => {
    const organizationWide = { organization_id: 'org-1', facility_id: null, facility_ids: [] };
    expect(roleAssignmentBody({ ...draft, scopeType: 'organization' }, reason)).toMatchObject(
      organizationWide,
    );
    expect(
      roleAssignmentBody(
        { ...draft, roleCode: 'organization_admin', scopeType: 'organization' },
        reason,
      ),
    ).toMatchObject(organizationWide);
  });

  it('sends no scope at all for the global system administrator role', () => {
    expect(roleAssignmentBody({ ...draft, roleCode: 'system_admin' }, reason)).toMatchObject({
      organization_id: null,
      facility_id: null,
      facility_ids: [],
    });
  });
});

describe('account helpers', () => {
  it('derives the editable draft from the current assignment', () => {
    expect(draftFromUser(user)).toEqual({
      roleCode: 'requester',
      organizationId: 'org-1',
      scopeType: 'facility',
      facilityId: 'facility-a',
      facilityIds: ['facility-a', 'facility-b'],
    });
  });

  it('maps permissions to capabilities and blocks self-management', () => {
    const capabilities = capabilitiesFrom(['user.approve', 'user.role.assign']);
    expect(capabilities).toMatchObject({ approve: true, assignRole: true, suspend: false });
    expect(canManageAccess(user, 'admin', capabilities)).toBe(true);
    expect(canManageAccess(user, user.id, capabilities)).toBe(false);
    expect(canManageAccess(user, 'admin', capabilitiesFrom(['user.approve']))).toBe(false);
  });

  it('treats pending and suspended accounts as activations', () => {
    expect(isActivation({ ...user, status: 'pending_approval' })).toBe(true);
    expect(isActivation({ ...user, status: 'suspended' })).toBe(true);
    expect(isActivation(user)).toBe(false);
  });

  it('offers only same-organization facilities that are not yet memberships', () => {
    const facilities = [
      { id: 'facility-a', organization_id: 'org-1', code: 'A', name: 'A' },
      { id: 'facility-c', organization_id: 'org-1', code: 'C', name: 'C' },
      { id: 'facility-x', organization_id: 'org-2', code: 'X', name: 'X' },
    ];
    expect(membershipCandidates(user, facilities).map((facility) => facility.id)).toEqual([
      'facility-c',
    ]);
  });

  it('summarises facility scope and page counts', () => {
    expect(facilityScopeSummary(user)).toBe('facility-a, facility-b');
    expect(facilityScopeSummary({ ...user, facility_ids: [], role_organization_id: 'org-1' })).toBe(
      'All facilities in assigned organization',
    );
    expect(facilityScopeSummary({ ...user, facility_ids: [] })).toBe('No facility scope');
    expect(totalPages(0)).toBe(1);
    expect(totalPages(101)).toBe(3);
  });

  it('moves the status filter after activation and rejection only', () => {
    const body = roleAssignmentBody(draft, reason);
    expect(statusAfter({ kind: 'activate', userId: 'u', body })).toBe('active');
    expect(statusAfter({ kind: 'reject', userId: 'u', reason: 'x' })).toBe('deactivated');
    expect(statusAfter({ kind: 'suspend', userId: 'u', reason: 'x' })).toBeNull();
  });
});
