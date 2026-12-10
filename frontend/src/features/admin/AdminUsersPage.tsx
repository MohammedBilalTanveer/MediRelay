import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { useAuth } from '../../app/useAuth';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { ErrorState, LoadingState } from '../../components/common/QueryState';
import {
  fetchAdminAccessOptions,
  fetchAdminUsers,
  type AdminRoleAssignment,
  type AdminUser,
} from '../../lib/api/adminUsers';
import { AccountAccessPanel } from './AccountAccessPanel';
import { AccountsTable } from './AccountsTable';
import {
  CONFIRM_COPY,
  runAdminAction,
  statusAfter,
  type AdminAction,
  type ConfirmedAction,
  type PasswordReset,
} from './adminActions';
import { USER_STATUSES, capabilitiesFrom, isActivation, totalPages } from './adminAccess';
import { TemporaryPasswordNotice } from './LifecycleActions';

const SUCCESS_MESSAGE = 'Account access updated.';
const RESET_MESSAGE = 'Temporary password created. Share it through an approved secure channel.';

function isPasswordReset(result: AdminUser | PasswordReset): result is PasswordReset {
  return 'temporary_password' in result;
}

interface NoticesProps {
  error: unknown;
  feedback: string | null;
  temporaryPassword: string | null;
  onClearPassword: () => void;
}

function Notices({ error, feedback, temporaryPassword, onClearPassword }: NoticesProps) {
  return (
    <>
      {error ? (
        <div
          role="alert"
          className="rounded-lg border border-critical/40 bg-critical/5 px-4 py-3 text-sm text-critical-ink"
        >
          {error instanceof Error ? error.message : 'The account change failed.'}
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
        <TemporaryPasswordNotice password={temporaryPassword} onClear={onClearPassword} />
      ) : null}
    </>
  );
}

function AdminHeader({
  status,
  onStatusChange,
}: {
  status: string;
  onStatusChange: (status: string) => void;
}) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div>
        <p className="text-xs font-semibold tracking-[0.12em] text-ink uppercase">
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
          onChange={(event) => onStatusChange(event.target.value)}
          className="min-h-10 rounded-md border border-control-border bg-surface px-3 text-sm"
        >
          {USER_STATUSES.map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </label>
    </header>
  );
}

/**
 * Lifecycle confirmation; every change needs a reason, which the audit log records.
 * Renders nothing until an action is chosen for a selected account.
 */
function LifecycleConfirmDialog({
  action,
  user,
  pending,
  error,
  onClose,
  onConfirm,
}: {
  action: ConfirmedAction | null;
  user: AdminUser | null;
  pending: boolean;
  error: unknown;
  onClose: () => void;
  onConfirm: (action: ConfirmedAction, user: AdminUser, reason: string) => void;
}) {
  if (!action || !user) return null;
  return (
    <ConfirmDialog
      open
      title={CONFIRM_COPY[action.kind].title}
      description={
        <>
          <p>{CONFIRM_COPY[action.kind].description}</p>
          <p>
            Account: <span className="font-medium text-ink">{user.display_name}</span>
          </p>
        </>
      }
      confirmLabel={CONFIRM_COPY[action.kind].confirmLabel}
      reason="required"
      reasonLabel="Reason for change"
      simulated={false}
      pending={pending}
      error={error}
      onClose={onClose}
      onConfirm={(reason) => onConfirm(action, user, reason ?? '')}
    />
  );
}

/** One page of accounts in a status, plus the roles and facilities an administrator may assign. */
function useAdminDirectory(status: string, page: number) {
  const usersQuery = useQuery({
    queryKey: ['admin-users', status, page],
    queryFn: () => fetchAdminUsers(status, page),
  });
  const optionsQuery = useQuery({
    queryKey: ['admin-user-access-options'],
    queryFn: fetchAdminAccessOptions,
  });
  return {
    usersQuery,
    optionsQuery,
    users: usersQuery.data?.items ?? [],
    total: usersQuery.data?.total ?? 0,
    options: optionsQuery.data,
    loadError: usersQuery.error ?? optionsQuery.error,
  };
}

export function AdminUsersPage() {
  const { auth } = useAuth();
  const queryClient = useQueryClient();
  const [status, setStatus] = useState('pending_approval');
  const [page, setPage] = useState(1);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [confirming, setConfirming] = useState<ConfirmedAction | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [temporaryPassword, setTemporaryPassword] = useState<string | null>(null);

  const { usersQuery, optionsQuery, users, total, options, loadError } = useAdminDirectory(
    status,
    page,
  );
  const mutation = useMutation({
    mutationFn: runAdminAction,
    onSuccess: async (result, action: AdminAction) => {
      setConfirming(null);
      setFeedback(isPasswordReset(result) ? RESET_MESSAGE : SUCCESS_MESSAGE);
      if (isPasswordReset(result)) setTemporaryPassword(result.temporary_password);
      const nextStatus = statusAfter(action);
      if (nextStatus) {
        setStatus(nextStatus);
        setPage(1);
      }
      await queryClient.invalidateQueries({ queryKey: ['admin-users'] });
    },
  });

  const selectedUser = users.find((user) => user.id === selectedId) ?? null;

  const retry = () => {
    mutation.reset();
    void usersQuery.refetch();
    void optionsQuery.refetch();
  };

  const selectUser = (user: AdminUser) => {
    setSelectedId(user.id);
    setFeedback(null);
    setTemporaryPassword(null);
    setConfirming(null);
    mutation.reset();
  };

  const openConfirmation = (action: ConfirmedAction) => {
    mutation.reset();
    setFeedback(null);
    setConfirming(action);
  };

  const closeConfirmation = () => {
    setConfirming(null);
    mutation.reset();
  };

  const saveAccess = async (user: AdminUser, body: AdminRoleAssignment) => {
    setFeedback(null);
    const kind = isActivation(user) ? 'activate' : 'assign';
    return mutation.mutateAsync({ kind, userId: user.id, body }).then(
      () => true,
      () => false,
    );
  };

  if (!auth || usersQuery.isPending || optionsQuery.isPending) {
    return <LoadingState label="Loading account administration…" />;
  }
  if (loadError || !options) {
    return (
      <ErrorState
        error={loadError ?? new Error('Access options are unavailable.')}
        onRetry={retry}
      />
    );
  }

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <AdminHeader
        status={status}
        onStatusChange={(next) => {
          setStatus(next);
          setPage(1);
          setSelectedId(null);
        }}
      />

      <p className="rounded-lg border border-line bg-surface-subtle px-4 py-3 text-sm text-ink-muted">
        Pending signup requests are visible to system administrators. Organization administrators
        manage operational users already assigned within their organization; administrator accounts
        are managed by system administrators.
      </p>

      <Notices
        error={confirming ? null : mutation.error}
        feedback={feedback}
        temporaryPassword={temporaryPassword}
        onClearPassword={() => setTemporaryPassword(null)}
      />

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.1fr)_minmax(24rem,0.9fr)]">
        <AccountsTable
          users={users}
          total={total}
          selectedId={selectedId}
          page={page}
          pageCount={totalPages(total)}
          onSelect={selectUser}
          onPageChange={setPage}
          onRefresh={() => void usersQuery.refetch()}
        />
        <AccountAccessPanel
          user={selectedUser}
          actorId={auth.user.id}
          capabilities={capabilitiesFrom(auth.user.permissions)}
          options={options}
          pending={mutation.isPending}
          onSaveAccess={saveAccess}
          onConfirm={openConfirmation}
        />
      </div>

      <LifecycleConfirmDialog
        action={confirming}
        user={selectedUser}
        pending={mutation.isPending}
        error={mutation.error}
        onClose={closeConfirmation}
        onConfirm={(action, user, reason) =>
          mutation.mutate({ ...action, userId: user.id, reason })
        }
      />
    </div>
  );
}
