import { useState } from 'react';

import type { AdminUser } from '../../lib/api/adminUsers';
import { facilityScopeSummary, membershipCandidates, type AdminFacility } from './adminAccess';

/** Read-only summary of the organizations and facilities an account can reach. */
export function AuthorizedScope({ user }: { user: AdminUser }) {
  return (
    <div className="border-t border-line pt-4">
      <h3 className="text-sm font-semibold text-ink">Authorized organizations</h3>
      <p className="mt-1 break-all text-xs text-ink-muted">
        {user.organization_ids.length > 0 ? user.organization_ids.join(', ') : 'None'}
      </p>
      <h3 className="mt-3 text-sm font-semibold text-ink">Authorized facilities</h3>
      <p className="mt-1 break-all text-xs text-ink-muted">{facilityScopeSummary(user)}</p>
    </div>
  );
}

interface MembershipPanelProps {
  user: AdminUser;
  facilities: readonly AdminFacility[];
  pending: boolean;
  /** Each request opens a confirmation that collects its own reason. */
  onAdd: (facilityId: string) => void;
  onRemove: (facilityId: string) => void;
}

export function MembershipPanel({
  user,
  facilities,
  pending,
  onAdd,
  onRemove,
}: MembershipPanelProps) {
  const [facilityToAdd, setFacilityToAdd] = useState('');
  const candidates = membershipCandidates(user, facilities);
  const facilityName = (id: string) => facilities.find((item) => item.id === id)?.name ?? id;

  return (
    <div className="space-y-3 border-t border-line pt-4">
      <h3 className="text-sm font-semibold text-ink">Facility memberships</h3>
      <p className="text-xs text-ink-muted">
        Memberships add facility access within the assigned organization.
      </p>
      <ul className="space-y-2">
        {user.facility_ids.map((id) => (
          <li key={id} className="flex items-center justify-between gap-2 text-sm">
            <span className="text-ink">{facilityName(id)}</span>
            {user.role_facility_id === id ? (
              <span className="text-xs text-ink-muted">Primary role scope</span>
            ) : (
              <button
                type="button"
                disabled={pending}
                onClick={() => onRemove(id)}
                aria-label={`Remove membership for ${facilityName(id)}`}
                className="text-xs font-semibold text-critical-ink underline disabled:opacity-50"
              >
                Remove
              </button>
            )}
          </li>
        ))}
      </ul>
      {candidates.length > 0 ? (
        <div className="flex flex-wrap gap-2">
          <select
            aria-label="Facility to add"
            value={facilityToAdd}
            onChange={(event) => setFacilityToAdd(event.target.value)}
            className="min-h-10 min-w-0 flex-1 rounded-md border border-control-border bg-surface px-3 text-sm"
          >
            <option value="">Select facility</option>
            {candidates.map((facility) => (
              <option key={facility.id} value={facility.id}>
                {facility.name}
              </option>
            ))}
          </select>
          <button
            type="button"
            disabled={!facilityToAdd || pending}
            onClick={() => onAdd(facilityToAdd)}
            className="rounded-md border border-line px-3 text-sm font-semibold text-ink hover:bg-surface-subtle disabled:opacity-50"
          >
            Add
          </button>
        </div>
      ) : null}
    </div>
  );
}
