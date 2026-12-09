import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { AuthContext } from '../../app/AuthContext';
import {
  activateAdminUser,
  fetchAdminAccessOptions,
  fetchAdminUsers,
  rejectAdminUser,
  revokeAdminUserRole,
  type AdminAccessOptions,
  type AdminUser,
} from '../../lib/api/adminUsers';
import type { AuthMeResponse } from '../../types/api';
import { AdminUsersPage } from './AdminUsersPage';

vi.mock('../../lib/api/adminUsers', () => ({
  activateAdminUser: vi.fn(),
  addAdminUserMembership: vi.fn(),
  assignAdminUserRole: vi.fn(),
  deactivateAdminUser: vi.fn(),
  fetchAdminAccessOptions: vi.fn(),
  fetchAdminUsers: vi.fn(),
  removeAdminUserMembership: vi.fn(),
  rejectAdminUser: vi.fn(),
  revokeAdminUserRole: vi.fn(),
  resetAdminUserPassword: vi.fn(),
  suspendAdminUser: vi.fn(),
}));

const pendingUser: AdminUser = {
  id: 'pending-user',
  email: 'pending@example.org',
  display_name: 'Pending Operator',
  status: 'pending_approval',
  must_change_password: false,
  last_login_at: null,
  created_at: '2026-12-01T10:00:00Z',
  role_code: null,
  role_organization_id: null,
  role_facility_id: null,
  organization_ids: [],
  facility_ids: [],
};

const accessOptions: AdminAccessOptions = {
  role_codes: ['approver', 'system_admin'],
  organizations: [{ id: 'organization-1', code: 'ORG', name: 'Test Organization' }],
  facilities: [],
};

const auth: AuthMeResponse = {
  user: {
    id: 'admin-user',
    email: 'admin@example.org',
    display_name: 'Administrator',
    status: 'active',
    must_change_password: false,
    organization_ids: [],
    facility_ids: [],
    roles: ['system_admin'],
    permissions: ['user.read', 'user.approve', 'user.role.assign'],
  },
  csrf_token: 'csrf-token',
};

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <AuthContext.Provider
        value={{
          meta: null,
          auth,
          loading: false,
          error: null,
          refresh: vi.fn().mockResolvedValue(true),
          clear: vi.fn(),
        }}
      >
        <AdminUsersPage />
      </AuthContext.Provider>
    </QueryClientProvider>,
  );
}

describe('AdminUsersPage', () => {
  beforeEach(() => {
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    vi.mocked(fetchAdminUsers).mockResolvedValue({
      items: [pendingUser],
      total: 1,
      page: 1,
      page_size: 50,
    });
    vi.mocked(fetchAdminAccessOptions).mockResolvedValue(accessOptions);
    vi.mocked(activateAdminUser).mockResolvedValue({
      ...pendingUser,
      status: 'active',
      role_code: 'approver',
      role_organization_id: 'organization-1',
      organization_ids: ['organization-1'],
    });
  });

  it('requires an explicit role, organization, and reason before activating a signup', async () => {
    const user = userEvent.setup();
    renderPage();
    await user.click(await screen.findByRole('button', { name: /Pending Operator/ }));

    await user.selectOptions(screen.getByLabelText('Role'), 'approver');
    await user.selectOptions(screen.getByLabelText('Organization'), 'organization-1');
    await user.type(screen.getByLabelText('Reason for change'), 'Verified by operations');
    await user.click(screen.getByRole('button', { name: 'Activate account' }));

    await waitFor(() => {
      expect(activateAdminUser).toHaveBeenCalledWith('pending-user', {
        reason: 'Verified by operations',
        role_code: 'approver',
        organization_id: 'organization-1',
        facility_id: null,
        facility_ids: [],
      });
    });
  });

  it('requires a reason and confirmation before rejecting a signup', async () => {
    const user = userEvent.setup();
    vi.mocked(rejectAdminUser).mockResolvedValue({
      ...pendingUser,
      status: 'deactivated',
    });
    renderPage();
    await user.click(await screen.findByRole('button', { name: /Pending Operator/ }));
    await user.type(screen.getByLabelText('Reason for change'), 'Signup was not approved');
    await user.click(screen.getByRole('button', { name: 'Reject request' }));

    await waitFor(() => {
      expect(window.confirm).toHaveBeenCalledOnce();
      expect(rejectAdminUser).toHaveBeenCalledWith('pending-user', {
        reason: 'Signup was not approved',
      });
    });
  });

  it('requires confirmation before revoking an active role', async () => {
    const activeUser: AdminUser = {
      ...pendingUser,
      id: 'active-user',
      display_name: 'Active Operator',
      status: 'active',
      role_code: 'viewer',
      role_organization_id: 'organization-1',
      organization_ids: ['organization-1'],
    };
    vi.mocked(fetchAdminUsers).mockResolvedValue({
      items: [activeUser],
      total: 1,
      page: 1,
      page_size: 50,
    });
    vi.mocked(revokeAdminUserRole).mockResolvedValue({
      ...activeUser,
      role_code: null,
      role_organization_id: null,
      organization_ids: [],
    });
    const user = userEvent.setup();
    renderPage();
    await user.click(await screen.findByRole('button', { name: /Active Operator/ }));
    await user.type(screen.getByLabelText('Reason for change'), 'Access is no longer needed');
    await user.click(screen.getByRole('button', { name: 'Revoke role and memberships' }));

    await waitFor(() => {
      expect(window.confirm).toHaveBeenCalledOnce();
      expect(revokeAdminUserRole).toHaveBeenCalledWith('active-user', {
        reason: 'Access is no longer needed',
      });
    });
  });
});
