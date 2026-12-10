import type { AdminAccessOptions, AdminRoleAssignment, AdminUser } from '../../lib/api/adminUsers';
import { AccessForm } from './AccessForm';
import type { ConfirmedAction } from './adminActions';
import {
  canManageAccess,
  canSubmitAccess,
  formatDate,
  statusLabel,
  type AdminCapabilities,
} from './adminAccess';
import { LifecycleActions } from './LifecycleActions';
import { AuthorizedScope, MembershipPanel } from './MembershipPanel';

interface AccountAccessPanelProps {
  user: AdminUser | null;
  actorId: string;
  capabilities: AdminCapabilities;
  options: AdminAccessOptions;
  pending: boolean;
  onSaveAccess: (user: AdminUser, body: AdminRoleAssignment) => Promise<boolean>;
  onConfirm: (action: ConfirmedAction) => void;
}

/** Detail panel for the selected account: role form, scope, memberships and lifecycle actions. */
export function AccountAccessPanel({
  user,
  actorId,
  capabilities,
  options,
  pending,
  onSaveAccess,
  onConfirm,
}: AccountAccessPanelProps) {
  if (!user) {
    return (
      <section
        aria-labelledby="access-heading"
        className="rounded-xl border border-line bg-surface p-5"
      >
        <h2 id="access-heading" className="font-semibold text-ink">
          Account access
        </h2>
        <p className="mt-2 text-sm text-ink-muted">
          Select an account to review or manage its access.
        </p>
      </section>
    );
  }

  return (
    <section
      aria-labelledby="access-heading"
      className="space-y-5 rounded-xl border border-line bg-surface p-5"
    >
      <header>
        <h2 id="access-heading" className="font-semibold text-ink">
          {user.display_name}
        </h2>
        <p className="mt-1 break-all text-sm text-ink-muted">{user.email}</p>
        <p className="mt-1 text-xs capitalize text-ink-muted">
          {statusLabel(user.status)} · Last sign-in {formatDate(user.last_login_at)}
        </p>
      </header>
      {canManageAccess(user, actorId, capabilities) ? (
        <AccessForm
          key={user.id}
          user={user}
          options={options}
          pending={pending}
          canSubmit={canSubmitAccess(user, capabilities)}
          canReject={capabilities.approve}
          onSubmit={(body) => onSaveAccess(user, body)}
          onReject={() => onConfirm({ kind: 'reject' })}
        />
      ) : null}
      <AuthorizedScope user={user} />
      {capabilities.assignMembership && user.role_facility_id ? (
        <MembershipPanel
          key={user.id}
          user={user}
          facilities={options.facilities}
          pending={pending}
          onAdd={(facilityId) => onConfirm({ kind: 'add-membership', facilityId })}
          onRemove={(facilityId) => onConfirm({ kind: 'remove-membership', facilityId })}
        />
      ) : null}
      <LifecycleActions
        user={user}
        actorId={actorId}
        capabilities={capabilities}
        pending={pending}
        onRequest={(kind) => onConfirm({ kind })}
      />
    </section>
  );
}
