import type { AdminUser } from '../../lib/api/adminUsers';
import type { AdminCapabilities } from './adminAccess';

export type LifecycleAction = 'revoke-role' | 'suspend' | 'deactivate' | 'reset-password';

interface LifecycleActionsProps {
  user: AdminUser;
  actorId: string;
  capabilities: AdminCapabilities;
  pending: boolean;
  /** Opens the confirmation for the chosen action; the dialog collects the reason. */
  onRequest: (action: LifecycleAction) => void;
}

const DANGER =
  'rounded-md border border-critical/40 px-3 py-2 text-sm font-semibold text-critical-ink hover:bg-critical/5 disabled:opacity-50';

/** Role revocation, suspension, deactivation and password reset for another active account. */
export function LifecycleActions({
  user,
  actorId,
  capabilities,
  pending,
  onRequest,
}: LifecycleActionsProps) {
  if (user.id === actorId) return null;
  const canRevoke = capabilities.assignRole && user.role_code !== null;
  const active = user.status === 'active';
  const statusActions =
    active && (capabilities.suspend || capabilities.deactivate || capabilities.resetPassword);

  return (
    <>
      {canRevoke ? (
        <div className="border-t border-line pt-4">
          <button
            type="button"
            disabled={pending}
            onClick={() => onRequest('revoke-role')}
            className={DANGER}
          >
            Revoke role and memberships
          </button>
        </div>
      ) : null}
      {statusActions ? (
        <div className="flex flex-wrap gap-2 border-t border-line pt-4">
          {capabilities.suspend ? (
            <button
              type="button"
              disabled={pending}
              onClick={() => onRequest('suspend')}
              className="rounded-md border border-warning/50 px-3 py-2 text-sm font-semibold text-ink hover:bg-warning/5 disabled:opacity-50"
            >
              Suspend account
            </button>
          ) : null}
          {capabilities.deactivate ? (
            <button
              type="button"
              disabled={pending}
              onClick={() => onRequest('deactivate')}
              className={DANGER}
            >
              Deactivate account
            </button>
          ) : null}
          {capabilities.resetPassword ? (
            <button
              type="button"
              disabled={pending}
              onClick={() => onRequest('reset-password')}
              className="rounded-md border border-line px-3 py-2 text-sm font-semibold text-ink hover:bg-surface-subtle disabled:opacity-50"
            >
              Reset password
            </button>
          ) : null}
        </div>
      ) : null}
    </>
  );
}

/** One-time display of an administrator-issued temporary password. */
export function TemporaryPasswordNotice({
  password,
  onClear,
}: {
  password: string;
  onClear: () => void;
}) {
  return (
    <section
      aria-label="Temporary password"
      className="rounded-lg border border-warning/40 bg-warning/5 p-4"
    >
      <h2 className="font-semibold text-ink">Temporary password — shown once</h2>
      <p className="mt-1 text-sm text-ink-muted">
        Deliver it through an approved secure channel. The user must change it at next sign-in.
      </p>
      <code className="mt-3 block select-all break-all rounded bg-surface px-3 py-2 text-sm text-ink">
        {password}
      </code>
      <button
        type="button"
        className="mt-3 text-sm font-semibold text-primary-ink underline"
        onClick={onClear}
      >
        Clear temporary password
      </button>
    </section>
  );
}
