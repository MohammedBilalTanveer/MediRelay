import { useState, type FormEvent } from 'react';

import { REASON_MAX, REASON_MIN } from '../../components/common/ConfirmDialog';
import type { AdminAccessOptions, AdminRoleAssignment, AdminUser } from '../../lib/api/adminUsers';
import {
  ORGANIZATION_ADMIN_ROLE,
  SYSTEM_ADMIN_ROLE,
  draftFromUser,
  facilitiesInOrganization,
  isActivation,
  roleAssignmentBody,
  type AccessDraft,
  type ScopeType,
} from './adminAccess';

interface AccessFormProps {
  user: AdminUser;
  options: AdminAccessOptions;
  pending: boolean;
  canSubmit: boolean;
  canReject: boolean;
  /** Resolves true when the change was saved, so the form can clear its reason. */
  onSubmit: (body: AdminRoleAssignment) => Promise<boolean>;
  onReject: () => void;
}

const SELECT_CLASS = 'min-h-10 rounded-md border border-control-border bg-surface px-3';
const LABEL_CLASS = 'grid gap-1 text-sm font-medium text-ink';

type Update = (patch: Partial<AccessDraft>) => void;
type Facility = AdminAccessOptions['facilities'][number];

interface FieldProps {
  draft: AccessDraft;
  options: AdminAccessOptions;
  update: Update;
}

function OrganizationField({ draft, options, update }: FieldProps) {
  if (draft.roleCode === SYSTEM_ADMIN_ROLE) {
    return <p className="text-xs text-ink-muted">System administrator access is global.</p>;
  }
  return (
    <label className={LABEL_CLASS}>
      Organization
      <select
        value={draft.organizationId}
        onChange={(event) =>
          update({ organizationId: event.target.value, facilityId: '', facilityIds: [] })
        }
        required
        className={SELECT_CLASS}
      >
        <option value="">Select organization</option>
        {options.organizations.map((organization) => (
          <option key={organization.id} value={organization.id}>
            {organization.name} ({organization.code})
          </option>
        ))}
      </select>
    </label>
  );
}

function FacilityFields({
  draft,
  facilities,
  update,
}: {
  draft: AccessDraft;
  facilities: Facility[];
  update: Update;
}) {
  const toggleMembership = (facilityId: string, checked: boolean) =>
    update({
      facilityIds: checked
        ? [...draft.facilityIds, facilityId]
        : draft.facilityIds.filter((value) => value !== facilityId),
    });
  return (
    <>
      <label className={LABEL_CLASS}>
        Primary facility
        <select
          value={draft.facilityId}
          onChange={(event) => update({ facilityId: event.target.value })}
          required
          className={SELECT_CLASS}
        >
          <option value="">Select facility</option>
          {facilities.map((facility) => (
            <option key={facility.id} value={facility.id}>
              {facility.name} ({facility.code})
            </option>
          ))}
        </select>
      </label>
      <fieldset className="grid gap-2">
        <legend className="text-sm font-medium text-ink">Additional facility memberships</legend>
        {facilities.map((facility) => (
          <label key={facility.id} className="flex items-center gap-2 text-sm text-ink">
            <input
              type="checkbox"
              checked={draft.facilityIds.includes(facility.id)}
              onChange={(event) => toggleMembership(facility.id, event.target.checked)}
            />
            {facility.name} ({facility.code})
          </label>
        ))}
      </fieldset>
    </>
  );
}

/** Organization, scope and facility choices; which appear depends on the role. */
function ScopeFields({ draft, options, update }: FieldProps) {
  const scoped = draft.roleCode !== SYSTEM_ADMIN_ROLE && draft.roleCode !== ORGANIZATION_ADMIN_ROLE;
  return (
    <>
      <OrganizationField draft={draft} options={options} update={update} />
      {scoped ? (
        <label className={LABEL_CLASS}>
          Scope
          <select
            value={draft.scopeType}
            onChange={(event) => update({ scopeType: event.target.value as ScopeType })}
            className={SELECT_CLASS}
          >
            <option value="organization">Entire organization</option>
            <option value="facility">Selected facility</option>
          </select>
        </label>
      ) : null}
      {scoped && draft.scopeType === 'facility' ? (
        <FacilityFields
          draft={draft}
          facilities={facilitiesInOrganization(options.facilities, draft.organizationId)}
          update={update}
        />
      ) : null}
    </>
  );
}

function ReasonField({
  reason,
  error,
  onChange,
}: {
  reason: string;
  error: string | null;
  onChange: (value: string) => void;
}) {
  return (
    <>
      <label className={LABEL_CLASS}>
        Reason for change
        <textarea
          value={reason}
          onChange={(event) => onChange(event.target.value)}
          minLength={REASON_MIN}
          maxLength={REASON_MAX}
          required
          rows={2}
          aria-invalid={error !== null}
          aria-describedby={error ? 'access-reason-error' : undefined}
          className="rounded-md border border-control-border bg-surface px-3 py-2"
        />
      </label>
      {error ? (
        <p id="access-reason-error" role="alert" className="text-xs text-critical-ink">
          {error}
        </p>
      ) : null}
    </>
  );
}

function submitLabel(pending: boolean, activation: boolean): string {
  if (pending) return 'Saving…';
  return activation ? 'Activate account' : 'Save role and scope';
}

/** Activation or role change for one account. Remount (key by user id) to reset the draft. */
export function AccessForm({
  user,
  options,
  pending,
  canSubmit,
  canReject,
  onSubmit,
  onReject,
}: AccessFormProps) {
  const [draft, setDraft] = useState<AccessDraft>(() => draftFromUser(user));
  const [reason, setReason] = useState('');
  const [reasonError, setReasonError] = useState<string | null>(null);
  const activation = isActivation(user);
  const update: Update = (patch) => setDraft((current) => ({ ...current, ...patch }));

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const trimmed = reason.trim();
    if (trimmed.length < REASON_MIN) {
      setReasonError(`Enter a reason of at least ${REASON_MIN} characters before saving.`);
      return;
    }
    setReasonError(null);
    if (!draft.roleCode) return;
    if (await onSubmit(roleAssignmentBody(draft, { reason: trimmed }))) setReason('');
  };

  return (
    <form onSubmit={submit} className="space-y-3 border-t border-line pt-4" noValidate>
      <h3 className="text-sm font-semibold text-ink">
        {activation ? 'Activate and assign access' : 'Change role and scope'}
      </h3>
      <label className={LABEL_CLASS}>
        Role
        <select
          value={draft.roleCode}
          onChange={(event) => update({ roleCode: event.target.value })}
          required
          className={SELECT_CLASS}
        >
          <option value="">Select role</option>
          {options.role_codes.map((code) => (
            <option key={code} value={code}>
              {code}
            </option>
          ))}
        </select>
      </label>
      <ScopeFields draft={draft} options={options} update={update} />
      <ReasonField reason={reason} error={reasonError} onChange={setReason} />
      <div className="flex flex-wrap gap-2">
        <button
          type="submit"
          disabled={pending || !canSubmit}
          className="min-h-10 rounded-md bg-sidebar px-4 py-2 text-sm font-semibold text-white hover:bg-[#23465a] disabled:opacity-50"
        >
          {submitLabel(pending, activation)}
        </button>
        {user.status === 'pending_approval' && canReject ? (
          <button
            type="button"
            disabled={pending}
            onClick={onReject}
            className="min-h-10 rounded-md border border-critical/40 px-4 py-2 text-sm font-semibold text-critical-ink hover:bg-critical/5 disabled:opacity-50"
          >
            Reject request
          </button>
        ) : null}
      </div>
    </form>
  );
}
