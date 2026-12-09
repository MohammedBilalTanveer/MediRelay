import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router';

import { useAuth } from '../../app/useAuth';
import { ErrorState, LoadingState } from '../../components/common/QueryState';
import { fetchAuthSessions, revokeAuthSession } from '../../lib/api/auth';
import type { AuthSession } from '../../types/api';

function formatTimestamp(value: string): string {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value));
}

function IdentifierList({ values, empty }: { values: string[]; empty: string }) {
  if (values.length === 0) return <p className="text-sm text-ink-muted">{empty}</p>;
  return (
    <ul className="flex flex-wrap gap-2">
      {values.map((value) => (
        <li key={value} className="rounded-md border border-line bg-surface-subtle px-2 py-1">
          <code className="text-xs text-ink">{value}</code>
        </li>
      ))}
    </ul>
  );
}

export function AccountPage() {
  const { auth } = useAuth();
  const queryClient = useQueryClient();
  const sessionsQuery = useQuery({
    queryKey: ['auth', 'sessions'],
    queryFn: fetchAuthSessions,
  });
  const revokeMutation = useMutation({
    mutationFn: revokeAuthSession,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['auth', 'sessions'] });
    },
  });
  const error = sessionsQuery.error ?? revokeMutation.error;
  const retrySessions = () => {
    revokeMutation.reset();
    void sessionsQuery.refetch();
  };

  if (!auth) return <LoadingState label="Loading account…" />;
  const { user } = auth;

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold tracking-[0.12em] text-secondary-ink uppercase">
            Account
          </p>
          <h1 className="mt-1 text-2xl font-semibold text-ink">Profile and access</h1>
          <p className="mt-1 text-sm text-ink-muted">
            Review your account details, assigned scope, and active sessions.
          </p>
        </div>
        <Link
          to="/change-password"
          className="rounded-md border border-line bg-surface px-3 py-2 text-sm font-semibold text-ink hover:bg-surface-subtle focus-visible:outline-primary"
        >
          Change password
        </Link>
      </header>

      <section
        aria-labelledby="profile-heading"
        className="rounded-xl border border-line bg-surface p-5"
      >
        <h2 id="profile-heading" className="text-base font-semibold text-ink">
          Personal details
        </h2>
        <dl className="mt-4 grid gap-4 sm:grid-cols-2">
          <div>
            <dt className="text-xs font-semibold uppercase tracking-wide text-ink-muted">Name</dt>
            <dd className="mt-1 text-sm text-ink">{user.display_name}</dd>
          </div>
          <div>
            <dt className="text-xs font-semibold uppercase tracking-wide text-ink-muted">Email</dt>
            <dd className="mt-1 break-all text-sm text-ink">{user.email}</dd>
          </div>
          <div>
            <dt className="text-xs font-semibold uppercase tracking-wide text-ink-muted">Status</dt>
            <dd className="mt-1 text-sm capitalize text-ink">{user.status.replaceAll('_', ' ')}</dd>
          </div>
          <div>
            <dt className="text-xs font-semibold uppercase tracking-wide text-ink-muted">Roles</dt>
            <dd className="mt-1 text-sm text-ink">
              {user.roles.length > 0 ? user.roles.join(', ') : 'No roles assigned'}
            </dd>
          </div>
        </dl>
      </section>

      <section
        aria-labelledby="scope-heading"
        className="rounded-xl border border-line bg-surface p-5"
      >
        <h2 id="scope-heading" className="text-base font-semibold text-ink">
          Authorized scope
        </h2>
        <p className="mt-1 text-sm text-ink-muted">
          These identifiers are the organization and facilities assigned to your account.
        </p>
        <div className="mt-4 grid gap-5">
          <div>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-muted">
              Organizations
            </h3>
            <IdentifierList values={user.organization_ids} empty="No organization assigned" />
          </div>
          <div>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-muted">
              Facilities
            </h3>
            <IdentifierList values={user.facility_ids} empty="No facility assigned" />
          </div>
        </div>
        <details className="mt-5 border-t border-line pt-4">
          <summary className="cursor-pointer text-sm font-semibold text-primary focus-visible:outline-primary">
            Effective permissions ({user.permissions.length})
          </summary>
          <IdentifierList values={user.permissions} empty="No permissions assigned" />
        </details>
      </section>

      <section
        aria-labelledby="sessions-heading"
        className="rounded-xl border border-line bg-surface p-5"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 id="sessions-heading" className="text-base font-semibold text-ink">
              Active sessions
            </h2>
            <p className="mt-1 text-sm text-ink-muted">
              Revoke sessions you no longer recognize or use.
            </p>
          </div>
          <button
            type="button"
            onClick={() => void sessionsQuery.refetch()}
            className="rounded-md border border-line px-3 py-1.5 text-sm font-semibold text-ink hover:bg-surface-subtle focus-visible:outline-primary"
          >
            Refresh
          </button>
        </div>
        {error ? (
          <div className="mt-4">
            <ErrorState error={error} onRetry={retrySessions} />
          </div>
        ) : sessionsQuery.isPending ? (
          <div className="mt-4">
            <LoadingState label="Loading sessions…" variant="panel" />
          </div>
        ) : !sessionsQuery.data?.items.length ? (
          <p className="mt-4 text-sm text-ink-muted">No active sessions found.</p>
        ) : (
          <ul className="mt-4 divide-y divide-line">
            {sessionsQuery.data.items.map((session: AuthSession) => (
              <li
                key={session.id}
                className="flex flex-wrap items-start justify-between gap-3 py-4 first:pt-0 last:pb-0"
              >
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-ink">
                    {session.is_current ? 'This device' : 'Active session'}
                  </p>
                  <p className="mt-1 text-xs text-ink-muted">
                    Last active {formatTimestamp(session.last_seen_at)}
                  </p>
                  <p className="mt-1 break-words text-xs text-ink-muted">
                    {session.user_agent_summary ?? 'Device details unavailable'}
                  </p>
                </div>
                {session.is_current ? (
                  <span className="rounded-full bg-surface-subtle px-2.5 py-1 text-xs font-medium text-ink-muted">
                    Current
                  </span>
                ) : (
                  <button
                    type="button"
                    disabled={revokeMutation.isPending}
                    onClick={() => revokeMutation.mutate(session.id)}
                    className="rounded-md border border-critical/40 px-3 py-1.5 text-sm font-semibold text-critical-ink hover:bg-critical/5 disabled:cursor-not-allowed disabled:opacity-60 focus-visible:outline-primary"
                  >
                    {revokeMutation.variables === session.id ? 'Revoking…' : 'Revoke'}
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
