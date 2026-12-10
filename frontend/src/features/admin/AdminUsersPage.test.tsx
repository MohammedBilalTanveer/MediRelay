import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { AuthContext } from '../../app/AuthContext';
import {
  activateAdminUser,
  fetchAdminAccessOptions,
  fetchAdminUsers,
  rejectAdminUser,
  resetAdminUserPassword,
  revokeAdminUserRole,
  suspendAdminUser,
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

const activeUser: AdminUser = {
  ...pendingUser,
  id: 'active-user',
  display_name: 'Active Operator',
  status: 'active',
  role_code: 'viewer',
  role_organization_id: 'organization-1',
  organization_ids: ['organization-1'],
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
    permissions: [
      'user.read',
      'user.approve',
      'user.role.assign',
      'user.suspend',
      'user.password.reset',
    ],
  },
  csrf_token: 'csrf-token',
};

function listUsers(...items: AdminUser[]) {
  vi.mocked(fetchAdminUsers).mockResolvedValue({
    items,
    total: items.length,
    page: 1,
    page_size: 50,
  });
}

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
    vi.spyOn(window, 'confirm');
    listUsers(pendingUser);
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
    expect(await screen.findByRole('status')).toHaveTextContent('Account access updated.');
  });

  it('does not save a role change without a reason', async () => {
    const user = userEvent.setup();
    renderPage();
    await user.click(await screen.findByRole('button', { name: /Pending Operator/ }));
    await user.selectOptions(screen.getByLabelText('Role'), 'approver');
    await user.selectOptions(screen.getByLabelText('Organization'), 'organization-1');
    await user.click(screen.getByRole('button', { name: 'Activate account' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('at least 3 characters');
    expect(activateAdminUser).not.toHaveBeenCalled();
  });

  it('rejects a signup through a dialog that collects its own reason', async () => {
    const user = userEvent.setup();
    vi.mocked(rejectAdminUser).mockResolvedValue({ ...pendingUser, status: 'deactivated' });
    renderPage();
    await user.click(await screen.findByRole('button', { name: /Pending Operator/ }));
    await user.click(screen.getByRole('button', { name: 'Reject request' }));

    const dialog = await screen.findByRole('dialog', { name: 'Reject signup request' });
    expect(within(dialog).queryByText('Simulated')).not.toBeInTheDocument();
    const confirm = within(dialog).getByRole('button', { name: 'Reject request' });
    expect(confirm).toBeDisabled();
    await user.type(within(dialog).getByLabelText('Reason for change'), 'Signup was not approved');
    await user.click(confirm);

    await waitFor(() => {
      expect(rejectAdminUser).toHaveBeenCalledWith('pending-user', {
        reason: 'Signup was not approved',
      });
    });
    expect(window.confirm).not.toHaveBeenCalled();
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  });

  it('revokes an active role only after the dialog is confirmed with a reason', async () => {
    listUsers(activeUser);
    vi.mocked(revokeAdminUserRole).mockResolvedValue({
      ...activeUser,
      role_code: null,
      role_organization_id: null,
      organization_ids: [],
    });
    const user = userEvent.setup();
    renderPage();
    await user.click(await screen.findByRole('button', { name: /Active Operator/ }));
    await user.click(screen.getByRole('button', { name: 'Revoke role and memberships' }));
    const dialog = await screen.findByRole('dialog', { name: 'Revoke role and memberships' });
    await user.click(within(dialog).getByRole('button', { name: 'Cancel' }));
    expect(revokeAdminUserRole).not.toHaveBeenCalled();

    await user.click(screen.getByRole('button', { name: 'Revoke role and memberships' }));
    const reopened = await screen.findByRole('dialog', { name: 'Revoke role and memberships' });
    await user.type(
      within(reopened).getByLabelText('Reason for change'),
      'Access is no longer needed',
    );
    await user.click(within(reopened).getByRole('button', { name: 'Revoke role' }));

    await waitFor(() => {
      expect(revokeAdminUserRole).toHaveBeenCalledWith('active-user', {
        reason: 'Access is no longer needed',
      });
    });
  });

  it('keeps the dialog open and shows the API error when suspension fails', async () => {
    listUsers(activeUser);
    vi.mocked(suspendAdminUser).mockRejectedValue(new Error('Account not found.'));
    const user = userEvent.setup();
    renderPage();
    await user.click(await screen.findByRole('button', { name: /Active Operator/ }));
    await user.click(screen.getByRole('button', { name: 'Suspend account' }));
    const dialog = await screen.findByRole('dialog', { name: 'Suspend account' });
    await user.type(within(dialog).getByLabelText('Reason for change'), 'Security review');
    await user.click(within(dialog).getByRole('button', { name: 'Suspend account' }));

    expect(await within(dialog).findByRole('alert')).toHaveTextContent('The action failed');
    expect(suspendAdminUser).toHaveBeenCalledWith('active-user', { reason: 'Security review' });
  });

  it('shows the temporary password once after a confirmed reset', async () => {
    listUsers(activeUser);
    vi.mocked(resetAdminUserPassword).mockResolvedValue({
      temporary_password: 'temporary-value-for-test',
      must_change_password: true,
    });
    const user = userEvent.setup();
    renderPage();
    await user.click(await screen.findByRole('button', { name: /Active Operator/ }));
    await user.click(screen.getByRole('button', { name: 'Reset password' }));
    const dialog = await screen.findByRole('dialog', { name: 'Reset password' });
    await user.type(within(dialog).getByLabelText('Reason for change'), 'User locked out');
    await user.click(within(dialog).getByRole('button', { name: 'Reset password' }));

    const notice = await screen.findByRole('region', { name: 'Temporary password' });
    expect(notice).toHaveTextContent('temporary-value-for-test');
    await user.click(within(notice).getByRole('button', { name: 'Clear temporary password' }));
    expect(screen.queryByText('temporary-value-for-test')).not.toBeInTheDocument();
  });

  it("does not offer access or lifecycle actions on the administrator's own account", async () => {
    listUsers({ ...activeUser, id: 'admin-user', display_name: 'Administrator' });
    const user = userEvent.setup();
    renderPage();
    await user.click(await screen.findByRole('button', { name: /Administrator/ }));
    expect(screen.queryByRole('button', { name: 'Suspend account' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Save role and scope' })).not.toBeInTheDocument();
    expect(
      screen.queryByRole('button', { name: 'Revoke role and memberships' }),
    ).not.toBeInTheDocument();
  });
});
