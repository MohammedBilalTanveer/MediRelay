import { useMemo, useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { useAuth } from '../../app/useAuth';
import { ErrorState, LoadingState } from '../../components/common/QueryState';
import {
  activateAdminUser,
  addAdminUserMembership,
  assignAdminUserRole,
  deactivateAdminUser,
  fetchAdminAccessOptions,
  fetchAdminUsers,
  removeAdminUserMembership,
  rejectAdminUser,
  revokeAdminUserRole,
  resetAdminUserPassword,
  suspendAdminUser,
  type AdminReason,
  type AdminRoleAssignment,
  type AdminUser,
} from '../../lib/api/adminUsers';

const USER_STATUSES = [
  ['all', 'All accounts'],
  ['pending_approval', 'Pending approval'],
  ['active', 'Active'],
  ['suspended', 'Suspended'],
  ['deactivated', 'Deactivated'],
] as const;

function formatDate(value: string | null): string {
  if (!value) return 'Never';
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(value));
}

function statusLabel(status: string): string {
  return status.replaceAll('_', ' ');
}

export function AdminUsersPage() {
  const { auth } = useAuth();
  const queryClient = useQueryClient();
  const [status, setStatus] = useState('pending_approval');
  const [page, setPage] = useState(1);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [roleCode, setRoleCode] = useState('');
  const [organizationId, setOrganizationId] = useState('');
  const [scopeType, setScopeType] = useState<'organization' | 'facility'>('organization');
  const [facilityId, setFacilityId] = useState('');
  const [facilityIds, setFacilityIds] = useState<string[]>([]);
  const [membershipFacilityId, setMembershipFacilityId] = useState('');
  const [reason, setReason] = useState('');
  const [feedback, setFeedback] = useState<string | null>(null);
  const [temporaryPassword, setTemporaryPassword] = useState<string | null>(null);
  const [resetPending, setResetPending] = useState(false);
  const [resetError, setResetError] = useState<unknown | null>(null);

  const usersQuery = useQuery({
    queryKey: ['admin-users', status, page],
    queryFn: () => fetchAdminUsers(status, page),
  });
  const optionsQuery = useQuery({
    queryKey: ['admin-user-access-options'],
    queryFn: fetchAdminAccessOptions,
  });
  const users = usersQuery.data?.items ?? [];
  const selectedUser = users.find((user) => user.id === selectedId) ?? null;
  const options = optionsQuery.data;
  const permissions = auth?.user.permissions ?? [];
  const canApprove = permissions.includes('user.approve');
  const canAssignRole = permissions.includes('user.role.assign');
  const canSuspend = permissions.includes('user.suspend');
  const canDeactivate = permissions.includes('user.deactivate');
  const canResetPassword = permissions.includes('user.password.reset');
  const canAssignMembership = permissions.includes('user.membership.assign');
  const canManageRole =
    selectedUser?.id !== auth?.user.id &&
    (selectedUser?.status === 'pending_approval' || selectedUser?.status === 'suspended'
      ? canApprove
      : canAssignRole);
  const isSystemAdminRole = roleCode === 'system_admin';
  const isOrganizationAdminRole = roleCode === 'organization_admin';
  const facilitiesInOrganization = useMemo(
    () =>
      options?.facilities.filter((facility) => facility.organization_id === organizationId) ?? [],
    [options?.facilities, organizationId],
  );
  const availableMembershipFacilities =
    selectedUser && options
      ? options.facilities.filter(
          (facility) =>
            selectedUser.organization_ids.includes(facility.organization_id) &&
            !selectedUser.facility_ids.includes(facility.id),
        )
      : [];
  const totalPages = Math.max(1, Math.ceil((usersQuery.data?.total ?? 0) / 50));

  const mutation = useMutation({
    mutationFn: async (
      action:
        | { kind: 'activate' | 'assign'; user: AdminUser; body: AdminRoleAssignment }
        | { kind: 'reject' | 'revoke-role'; user: AdminUser; body: AdminReason }
        | { kind: 'suspend' | 'deactivate'; user: AdminUser; body: AdminReason }
        | {
            kind: 'add-membership';
            user: AdminUser;
            body: AdminReason & { facility_id: string };
          }
        | {
            kind: 'remove-membership';
            user: AdminUser;
            facilityId: string;
            body: AdminReason;
          },
    ) => {
      switch (action.kind) {
        case 'activate':
          return activateAdminUser(action.user.id, action.body);
        case 'assign':
          return assignAdminUserRole(action.user.id, action.body);
        case 'reject':
          return rejectAdminUser(action.user.id, action.body);
        case 'revoke-role':
          return revokeAdminUserRole(action.user.id, action.body);
        case 'suspend':
          return suspendAdminUser(action.user.id, action.body);
        case 'deactivate':
          return deactivateAdminUser(action.user.id, action.body);
        case 'add-membership':
          return addAdminUserMembership(action.user.id, action.body);
        case 'remove-membership':
          return removeAdminUserMembership(action.user.id, action.facilityId, action.body);
      }
    },
    onSuccess: async (_result, action) => {
      setFeedback('Account access updated.');
      setReason('');
      if (action.kind === 'activate') {
        setStatus('active');
        setPage(1);
      } else if (action.kind === 'reject') {
        setStatus('deactivated');
        setPage(1);
      }
      await queryClient.invalidateQueries({ queryKey: ['admin-users'] });
    },
  });

  const actionError = mutation.error ?? resetError;
  const currentPageError = usersQuery.error ?? optionsQuery.error;
  const retry = () => {
    mutation.reset();
    setResetError(null);
    void usersQuery.refetch();
    void optionsQuery.refetch();
  };

  const requireReason = (): AdminReason | null => {
    const normalized = reason.trim();
    if (normalized.length < 3) {
      setFeedback('Enter a reason of at least 3 characters before making this change.');
      return null;
    }
    return { reason: normalized };
  };

  const submitRole = (event: FormEvent) => {
    event.preventDefault();
    if (!selectedUser || !roleCode) return;
    const reasonBody = requireReason();
    if (!reasonBody) return;
    const roleBody: AdminRoleAssignment = {
      ...reasonBody,
      role_code: roleCode,
      organization_id:
        isSystemAdminRole || scopeType === 'facility' ? null : organizationId || null,
      facility_id:
        isSystemAdminRole || isOrganizationAdminRole || scopeType === 'organization'
          ? null
          : facilityId || null,
      facility_ids:
        isSystemAdminRole || isOrganizationAdminRole || scopeType === 'organization'
          ? []
          : facilityIds,
    };
    mutation.mutate({
      kind:
        selectedUser.status === 'pending_approval' || selectedUser.status === 'suspended'
          ? 'activate'
          : 'assign',
      user: selectedUser,
      body: roleBody,
    });
  };

  const updateStatus = (kind: 'suspend' | 'deactivate') => {
    if (!selectedUser) return;
    const reasonBody = requireReason();
    if (
      reasonBody &&
      window.confirm(
        kind === 'suspend'
          ? 'Suspend this account and revoke its sessions?'
          : 'Deactivate this account and revoke its sessions?',
      )
    ) {
      mutation.mutate({ kind, user: selectedUser, body: reasonBody });
    }
  };

  const rejectSignup = () => {
    if (!selectedUser) return;
    const reasonBody = requireReason();
    if (
      reasonBody &&
      window.confirm('Reject this signup request? The account will not be able to sign in.')
    ) {
      mutation.mutate({ kind: 'reject', user: selectedUser, body: reasonBody });
    }
  };

  const revokeRole = () => {
    if (!selectedUser) return;
    const reasonBody = requireReason();
    if (
      reasonBody &&
      window.confirm('Revoke this role and all facility memberships? Active sessions will end.')
    ) {
      mutation.mutate({ kind: 'revoke-role', user: selectedUser, body: reasonBody });
    }
  };

  const resetPassword = async () => {
    if (!selectedUser) return;
    const reasonBody = requireReason();
    if (!reasonBody) return;
    if (!window.confirm('Reset this account password and revoke all active sessions?')) return;
    setResetPending(true);
    setResetError(null);
    try {
      const result = await resetAdminUserPassword(selectedUser.id, reasonBody);
      setTemporaryPassword(result.temporary_password);
      setFeedback('Temporary password created. Share it through an approved secure channel.');
      setReason('');
      await queryClient.invalidateQueries({ queryKey: ['admin-users'] });
    } catch (error) {
      setResetError(error);
    } finally {
      setResetPending(false);
    }
  };

  const addMembership = () => {
    if (!selectedUser || !membershipFacilityId) return;
    const reasonBody = requireReason();
    if (reasonBody) {
      mutation.mutate({
        kind: 'add-membership',
        user: selectedUser,
        body: { ...reasonBody, facility_id: membershipFacilityId },
      });
    }
  };

  const selectUser = (user: AdminUser) => {
    setSelectedId(user.id);
    setRoleCode(user.role_code ?? '');
    setOrganizationId(user.role_organization_id ?? user.organization_ids[0] ?? '');
    setScopeType(user.role_facility_id ? 'facility' : 'organization');
    setFacilityId(user.role_facility_id ?? '');
    setFacilityIds(user.facility_ids);
    setMembershipFacilityId('');
    setReason('');
    setFeedback(null);
    setTemporaryPassword(null);
    setResetError(null);
    mutation.reset();
  };

  if (!auth || usersQuery.isPending || optionsQuery.isPending) {
    return <LoadingState label="Loading account administration…" />;
  }
  if (currentPageError || !options) {
    return (
      <ErrorState
        error={currentPageError ?? new Error('Access options are unavailable.')}
        onRetry={retry}
      />
    );
  }

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold tracking-[0.12em] text-secondary-ink uppercase">
            Access governance
          </p>
          <h1 className="mt-1 text-2xl font-semibold text-ink">User administration</h1>
          <p className="mt-1 max-w-2xl text-sm text-ink-muted">
            Review account access, assign one active role, manage facility memberships, and revoke
            credentials when needed.
          </p>
        </div>
        <label className="grid gap-1 text-sm font-medium text-ink">
          Account status
          <select
            value={status}
            onChange={(event) => {
              setStatus(event.target.value);
              setPage(1);
              setSelectedId(null);
            }}
            className="min-h-10 rounded-md border border-line bg-surface px-3 text-sm"
          >
            {USER_STATUSES.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
      </header>

      <p className="rounded-lg border border-line bg-surface-subtle px-4 py-3 text-sm text-ink-muted">
        Pending signup requests are visible to system administrators. Organization administrators
        manage users already assigned within their organization.
      </p>

      {actionError ? (
        <div
          role="alert"
          className="rounded-lg border border-critical/40 bg-critical/5 px-4 py-3 text-sm text-critical-ink"
        >
          {actionError instanceof Error ? actionError.message : 'The account change failed.'}
        </div>
      ) : null}
      {feedback ? (
        <p
          role="status"
          className="rounded-lg border border-line bg-surface px-4 py-3 text-sm text-ink"
        >
          {feedback}
        </p>
      ) : null}
      {temporaryPassword ? (
        <section
          aria-label="Temporary password"
          className="rounded-lg border border-warning/40 bg-warning/5 p-4"
        >
          <h2 className="font-semibold text-ink">Temporary password — shown once</h2>
          <p className="mt-1 text-sm text-ink-muted">
            Deliver it through an approved secure channel. The user must change it at next sign-in.
          </p>
          <code className="mt-3 block select-all break-all rounded bg-surface px-3 py-2 text-sm text-ink">
            {temporaryPassword}
          </code>
          <button
            type="button"
            className="mt-3 text-sm font-semibold text-primary underline"
            onClick={() => setTemporaryPassword(null)}
          >
            Clear temporary password
          </button>
        </section>
      ) : null}

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.1fr)_minmax(24rem,0.9fr)]">
        <section
          aria-labelledby="accounts-heading"
          className="overflow-hidden rounded-xl border border-line bg-surface"
        >
          <div className="flex items-center justify-between border-b border-line px-4 py-3">
            <div>
              <h2 id="accounts-heading" className="font-semibold text-ink">
                Accounts
              </h2>
              <p className="text-xs text-ink-muted">
                {usersQuery.data?.total ?? 0} matching accounts
              </p>
            </div>
            <button
              type="button"
              onClick={() => void usersQuery.refetch()}
              className="rounded-md border border-line px-3 py-1.5 text-sm font-medium text-ink hover:bg-surface-subtle"
            >
              Refresh
            </button>
          </div>
          {users.length === 0 ? (
            <p className="p-5 text-sm text-ink-muted">No accounts match this status.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[36rem] text-left text-sm">
                <thead className="bg-surface-subtle text-xs uppercase tracking-wide text-ink-muted">
                  <tr>
                    <th scope="col" className="px-4 py-2.5">
                      Account
                    </th>
                    <th scope="col" className="px-4 py-2.5">
                      Status
                    </th>
                    <th scope="col" className="px-4 py-2.5">
                      Role
                    </th>
                    <th scope="col" className="px-4 py-2.5">
                      Created
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {users.map((user) => (
                    <tr
                      key={user.id}
                      className={
                        selectedId === user.id ? 'bg-primary/5' : 'hover:bg-surface-subtle'
                      }
                    >
                      <td className="px-4 py-3">
                        <button
                          type="button"
                          aria-pressed={selectedId === user.id}
                          onClick={() => selectUser(user)}
                          className="text-left focus-visible:outline-primary"
                        >
                          <span className="block font-semibold text-ink">{user.display_name}</span>
                          <span className="block break-all text-xs text-ink-muted">
                            {user.email}
                          </span>
                        </button>
                      </td>
                      <td className="px-4 py-3 capitalize text-ink">{statusLabel(user.status)}</td>
                      <td className="px-4 py-3 text-ink">{user.role_code ?? 'Unassigned'}</td>
                      <td className="px-4 py-3 text-ink-muted">{formatDate(user.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <div className="flex items-center justify-between border-t border-line px-4 py-3 text-sm">
            <span className="text-ink-muted">
              Page {page} of {totalPages}
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((value) => value - 1)}
                className="rounded-md border border-line px-3 py-1.5 text-ink disabled:opacity-50"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage((value) => value + 1)}
                className="rounded-md border border-line px-3 py-1.5 text-ink disabled:opacity-50"
              >
                Next
              </button>
            </div>
          </div>
        </section>

        <section
          aria-labelledby="access-heading"
          className="rounded-xl border border-line bg-surface p-5"
        >
          {!selectedUser ? (
            <div>
              <h2 id="access-heading" className="font-semibold text-ink">
                Account access
              </h2>
              <p className="mt-2 text-sm text-ink-muted">
                Select an account to review or manage its access.
              </p>
            </div>
          ) : (
            <div className="space-y-5">
              <header>
                <h2 id="access-heading" className="font-semibold text-ink">
                  {selectedUser.display_name}
                </h2>
                <p className="mt-1 break-all text-sm text-ink-muted">{selectedUser.email}</p>
                <p className="mt-1 text-xs capitalize text-ink-muted">
                  {statusLabel(selectedUser.status)} · Last sign-in{' '}
                  {formatDate(selectedUser.last_login_at)}
                </p>
              </header>

              {canManageRole ? (
                <form onSubmit={submitRole} className="space-y-3 border-t border-line pt-4">
                  <h3 className="text-sm font-semibold text-ink">
                    {selectedUser.status === 'pending_approval' ||
                    selectedUser.status === 'suspended'
                      ? 'Activate and assign access'
                      : 'Change role and scope'}
                  </h3>
                  <label className="grid gap-1 text-sm font-medium text-ink">
                    Role
                    <select
                      value={roleCode}
                      onChange={(event) => setRoleCode(event.target.value)}
                      required
                      className="min-h-10 rounded-md border border-line bg-surface px-3"
                    >
                      <option value="">Select role</option>
                      {options.role_codes.map((code) => (
                        <option key={code} value={code}>
                          {code}
                        </option>
                      ))}
                    </select>
                  </label>
                  {!isSystemAdminRole ? (
                    <>
                      <label className="grid gap-1 text-sm font-medium text-ink">
                        Organization
                        <select
                          value={organizationId}
                          onChange={(event) => {
                            setOrganizationId(event.target.value);
                            setFacilityId('');
                            setFacilityIds([]);
                          }}
                          required
                          className="min-h-10 rounded-md border border-line bg-surface px-3"
                        >
                          <option value="">Select organization</option>
                          {options.organizations.map((organization) => (
                            <option key={organization.id} value={organization.id}>
                              {organization.name} ({organization.code})
                            </option>
                          ))}
                        </select>
                      </label>
                      {!isOrganizationAdminRole ? (
                        <label className="grid gap-1 text-sm font-medium text-ink">
                          Scope
                          <select
                            value={scopeType}
                            onChange={(event) =>
                              setScopeType(event.target.value as 'organization' | 'facility')
                            }
                            className="min-h-10 rounded-md border border-line bg-surface px-3"
                          >
                            <option value="organization">Entire organization</option>
                            <option value="facility">Selected facility</option>
                          </select>
                        </label>
                      ) : null}
                      {!isOrganizationAdminRole && scopeType === 'facility' ? (
                        <>
                          <label className="grid gap-1 text-sm font-medium text-ink">
                            Primary facility
                            <select
                              value={facilityId}
                              onChange={(event) => setFacilityId(event.target.value)}
                              required
                              className="min-h-10 rounded-md border border-line bg-surface px-3"
                            >
                              <option value="">Select facility</option>
                              {facilitiesInOrganization.map((facility) => (
                                <option key={facility.id} value={facility.id}>
                                  {facility.name} ({facility.code})
                                </option>
                              ))}
                            </select>
                          </label>
                          <fieldset className="grid gap-2">
                            <legend className="text-sm font-medium text-ink">
                              Additional facility memberships
                            </legend>
                            {facilitiesInOrganization.map((facility) => (
                              <label
                                key={facility.id}
                                className="flex items-center gap-2 text-sm text-ink"
                              >
                                <input
                                  type="checkbox"
                                  checked={facilityIds.includes(facility.id)}
                                  onChange={(event) =>
                                    setFacilityIds((current) =>
                                      event.target.checked
                                        ? [...current, facility.id]
                                        : current.filter((value) => value !== facility.id),
                                    )
                                  }
                                />
                                {facility.name} ({facility.code})
                              </label>
                            ))}
                          </fieldset>
                        </>
                      ) : null}
                    </>
                  ) : (
                    <p className="text-xs text-ink-muted">System administrator access is global.</p>
                  )}
                  <label className="grid gap-1 text-sm font-medium text-ink">
                    Reason for change
                    <textarea
                      value={reason}
                      onChange={(event) => setReason(event.target.value)}
                      minLength={3}
                      maxLength={500}
                      required
                      rows={2}
                      className="rounded-md border border-line bg-surface px-3 py-2"
                    />
                  </label>
                  <button
                    type="submit"
                    disabled={
                      mutation.isPending ||
                      (selectedUser.status === 'pending_approval' ||
                      selectedUser.status === 'suspended'
                        ? !canApprove
                        : !canAssignRole)
                    }
                    className="min-h-10 rounded-md bg-sidebar px-4 py-2 text-sm font-semibold text-white hover:bg-[#23465a] disabled:opacity-50"
                  >
                    {mutation.isPending
                      ? 'Saving…'
                      : selectedUser.status === 'pending_approval' ||
                          selectedUser.status === 'suspended'
                        ? 'Activate account'
                        : 'Save role and scope'}
                  </button>
                  {selectedUser.status === 'pending_approval' && canApprove ? (
                    <button
                      type="button"
                      disabled={mutation.isPending}
                      onClick={rejectSignup}
                      className="ml-2 min-h-10 rounded-md border border-critical/40 px-4 py-2 text-sm font-semibold text-critical-ink hover:bg-critical/5 disabled:opacity-50"
                    >
                      Reject request
                    </button>
                  ) : null}
                </form>
              ) : null}

              <div className="border-t border-line pt-4">
                <h3 className="text-sm font-semibold text-ink">Authorized organizations</h3>
                <p className="mt-1 break-all text-xs text-ink-muted">
                  {selectedUser.organization_ids.length
                    ? selectedUser.organization_ids.join(', ')
                    : 'None'}
                </p>
                <h3 className="mt-3 text-sm font-semibold text-ink">Authorized facilities</h3>
                <p className="mt-1 break-all text-xs text-ink-muted">
                  {selectedUser.facility_ids.length
                    ? selectedUser.facility_ids.join(', ')
                    : selectedUser.role_organization_id
                      ? 'All facilities in assigned organization'
                      : 'No facility scope'}
                </p>
              </div>

              {canAssignMembership && selectedUser.role_facility_id ? (
                <div className="space-y-3 border-t border-line pt-4">
                  <h3 className="text-sm font-semibold text-ink">Facility memberships</h3>
                  <p className="text-xs text-ink-muted">
                    Memberships add facility access within the assigned organization.
                  </p>
                  <ul className="space-y-2">
                    {selectedUser.facility_ids.map((id) => {
                      const facility = options.facilities.find((item) => item.id === id);
                      const isPrimary = selectedUser.role_facility_id === id;
                      return (
                        <li key={id} className="flex items-center justify-between gap-2 text-sm">
                          <span className="text-ink">{facility?.name ?? id}</span>
                          {!isPrimary ? (
                            <button
                              type="button"
                              disabled={mutation.isPending || resetPending}
                              onClick={() => {
                                const reasonBody = requireReason();
                                if (
                                  reasonBody &&
                                  window.confirm('Remove this facility membership?')
                                ) {
                                  mutation.mutate({
                                    kind: 'remove-membership',
                                    user: selectedUser,
                                    facilityId: id,
                                    body: reasonBody,
                                  });
                                }
                              }}
                              className="text-xs font-semibold text-critical-ink underline disabled:opacity-50"
                            >
                              Remove
                            </button>
                          ) : (
                            <span className="text-xs text-ink-muted">Primary role scope</span>
                          )}
                        </li>
                      );
                    })}
                  </ul>
                  {availableMembershipFacilities.length ? (
                    <div className="flex flex-wrap gap-2">
                      <select
                        aria-label="Facility to add"
                        value={membershipFacilityId}
                        onChange={(event) => setMembershipFacilityId(event.target.value)}
                        className="min-h-10 min-w-0 flex-1 rounded-md border border-line bg-surface px-3 text-sm"
                      >
                        <option value="">Select facility</option>
                        {availableMembershipFacilities.map((facility) => (
                          <option key={facility.id} value={facility.id}>
                            {facility.name}
                          </option>
                        ))}
                      </select>
                      <button
                        type="button"
                        disabled={!membershipFacilityId || mutation.isPending}
                        onClick={addMembership}
                        className="rounded-md border border-line px-3 text-sm font-semibold text-ink hover:bg-surface-subtle disabled:opacity-50"
                      >
                        Add
                      </button>
                    </div>
                  ) : null}
                </div>
              ) : null}

              {canAssignRole &&
              selectedUser.role_code !== null &&
              selectedUser.id !== auth.user.id ? (
                <div className="border-t border-line pt-4">
                  <button
                    type="button"
                    disabled={mutation.isPending}
                    onClick={revokeRole}
                    className="rounded-md border border-critical/40 px-3 py-2 text-sm font-semibold text-critical-ink hover:bg-critical/5 disabled:opacity-50"
                  >
                    Revoke role and memberships
                  </button>
                </div>
              ) : null}

              {(canSuspend || canDeactivate || canResetPassword) &&
              selectedUser.status === 'active' &&
              selectedUser.id !== auth.user.id ? (
                <div className="flex flex-wrap gap-2 border-t border-line pt-4">
                  {canSuspend ? (
                    <button
                      type="button"
                      disabled={mutation.isPending || resetPending}
                      onClick={() => updateStatus('suspend')}
                      className="rounded-md border border-warning/50 px-3 py-2 text-sm font-semibold text-ink hover:bg-warning/5 disabled:opacity-50"
                    >
                      Suspend account
                    </button>
                  ) : null}
                  {canDeactivate ? (
                    <button
                      type="button"
                      disabled={mutation.isPending || resetPending}
                      onClick={() => updateStatus('deactivate')}
                      className="rounded-md border border-critical/40 px-3 py-2 text-sm font-semibold text-critical-ink hover:bg-critical/5 disabled:opacity-50"
                    >
                      Deactivate account
                    </button>
                  ) : null}
                  {canResetPassword ? (
                    <button
                      type="button"
                      disabled={mutation.isPending}
                      onClick={resetPassword}
                      className="rounded-md border border-line px-3 py-2 text-sm font-semibold text-ink hover:bg-surface-subtle disabled:opacity-50"
                    >
                      {resetPending ? 'Resetting…' : 'Reset password'}
                    </button>
                  ) : null}
                </div>
              ) : null}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
