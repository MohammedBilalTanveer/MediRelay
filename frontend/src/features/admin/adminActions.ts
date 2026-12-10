/** Account-administration actions: request dispatch and confirmation copy. */
import {
  activateAdminUser,
  addAdminUserMembership,
  assignAdminUserRole,
  deactivateAdminUser,
  removeAdminUserMembership,
  rejectAdminUser,
  resetAdminUserPassword,
  revokeAdminUserRole,
  suspendAdminUser,
  type AdminRoleAssignment,
  type AdminUser,
} from '../../lib/api/adminUsers';
import type { LifecycleAction } from './LifecycleActions';

/** Actions confirmed in a dialog that collects their own reason. */
export type ConfirmedAction =
  | { kind: LifecycleAction | 'reject' }
  | { kind: 'add-membership' | 'remove-membership'; facilityId: string };

export type AdminAction =
  | { kind: 'activate' | 'assign'; userId: string; body: AdminRoleAssignment }
  | (ConfirmedAction & { userId: string; reason: string });

export type PasswordReset = Awaited<ReturnType<typeof resetAdminUserPassword>>;

export const CONFIRM_COPY: Record<
  ConfirmedAction['kind'],
  { title: string; description: string; confirmLabel: string }
> = {
  reject: {
    title: 'Reject signup request',
    description: 'The account will not be able to sign in. This is recorded in the audit trail.',
    confirmLabel: 'Reject request',
  },
  'revoke-role': {
    title: 'Revoke role and memberships',
    description: 'The role and all facility memberships are removed. Active sessions will end.',
    confirmLabel: 'Revoke role',
  },
  suspend: {
    title: 'Suspend account',
    description: 'The account cannot sign in until it is reactivated. Active sessions will end.',
    confirmLabel: 'Suspend account',
  },
  deactivate: {
    title: 'Deactivate account',
    description: 'The account is permanently disabled. Active sessions will end.',
    confirmLabel: 'Deactivate account',
  },
  'reset-password': {
    title: 'Reset password',
    description:
      'A temporary password is issued and shown once. Active sessions end and the user must change it at next sign-in.',
    confirmLabel: 'Reset password',
  },
  'add-membership': {
    title: 'Add facility membership',
    description: 'The account gains access to this facility within its organization.',
    confirmLabel: 'Add membership',
  },
  'remove-membership': {
    title: 'Remove facility membership',
    description: 'The account loses access to this facility.',
    confirmLabel: 'Remove membership',
  },
};

export function runAdminAction(action: AdminAction): Promise<AdminUser | PasswordReset> {
  switch (action.kind) {
    case 'activate':
      return activateAdminUser(action.userId, action.body);
    case 'assign':
      return assignAdminUserRole(action.userId, action.body);
    case 'reject':
      return rejectAdminUser(action.userId, { reason: action.reason });
    case 'revoke-role':
      return revokeAdminUserRole(action.userId, { reason: action.reason });
    case 'suspend':
      return suspendAdminUser(action.userId, { reason: action.reason });
    case 'deactivate':
      return deactivateAdminUser(action.userId, { reason: action.reason });
    case 'reset-password':
      return resetAdminUserPassword(action.userId, { reason: action.reason });
    case 'add-membership':
      return addAdminUserMembership(action.userId, {
        reason: action.reason,
        facility_id: action.facilityId,
      });
    case 'remove-membership':
      return removeAdminUserMembership(action.userId, action.facilityId, {
        reason: action.reason,
      });
  }
}

/** The status filter to show after an action, when the action moves the account out of view. */
export function statusAfter(action: AdminAction): string | null {
  if (action.kind === 'activate') return 'active';
  if (action.kind === 'reject') return 'deactivated';
  return null;
}
