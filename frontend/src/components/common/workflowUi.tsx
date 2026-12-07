import type { ReactNode } from 'react';

import { formatDateTime } from '../../lib/workflow';
import type { AuditLogEntry, ProcurementStatus, TransferStatus } from '../../types/api';
import { StatusBadge, type StatusTone } from './StatusBadge';
import { labelize } from './labels';

const TRANSFER_TONE: Record<TransferStatus, StatusTone> = {
  draft: 'neutral',
  proposed: 'warning',
  approved: 'info',
  rejected: 'critical',
  cancelled: 'neutral',
  dispatched_simulated: 'info',
  received_simulated: 'success',
};

const PROCUREMENT_TONE: Record<ProcurementStatus, StatusTone> = {
  proposed: 'warning',
  approved: 'info',
  rejected: 'critical',
  cancelled: 'neutral',
  ordered_simulated: 'info',
  received_simulated: 'success',
};

export function TransferStatusBadge({ status }: { status: TransferStatus }) {
  return <StatusBadge tone={TRANSFER_TONE[status]} label={labelize(status)} />;
}

export function ProcurementStatusBadge({ status }: { status: ProcurementStatus }) {
  return <StatusBadge tone={PROCUREMENT_TONE[status]} label={labelize(status)} />;
}

interface ActionButtonProps {
  children: ReactNode;
  onClick: () => void;
  disabledReason?: string | null;
  variant?: 'primary' | 'secondary' | 'danger';
}

const variantClass = {
  primary: 'bg-primary text-white hover:bg-sidebar-active',
  secondary: 'border border-line bg-surface text-ink hover:bg-surface-muted',
  danger: 'border border-critical/50 bg-surface text-critical-ink hover:bg-critical/5',
};

/** Simulated demo action; a disabled button always carries its reason as a tooltip. */
export function ActionButton({
  children,
  onClick,
  disabledReason,
  variant = 'secondary',
}: ActionButtonProps) {
  const disabled = Boolean(disabledReason);
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      title={disabledReason ?? undefined}
      className={`rounded-md px-3 py-1.5 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-50 ${variantClass[variant]}`}
    >
      {children}
    </button>
  );
}

export function SimulatedBadge() {
  return (
    <span className="rounded border border-warning/50 bg-warning/10 px-1.5 py-0.5 text-xs font-semibold text-warning-ink">
      Simulated
    </span>
  );
}

function renderValue(value: unknown): string {
  if (value === null || value === undefined) return '—';
  if (typeof value === 'object') return JSON.stringify(value);
  return String(value);
}

/** Before/after state rendered as a key/value table (not raw JSON). */
export function StateTable({
  caption,
  state,
}: {
  caption: string;
  state: Record<string, unknown> | null;
}) {
  if (!state || Object.keys(state).length === 0) {
    return <p className="text-sm text-ink-muted">{caption}: none recorded.</p>;
  }
  return (
    <table className="w-full border-collapse text-left text-sm">
      <caption className="pb-1 text-left text-xs font-semibold uppercase tracking-wide text-ink-muted">
        {caption}
      </caption>
      <tbody>
        {Object.entries(state).map(([key, value]) => (
          <tr key={key}>
            <th scope="row" className="border-b border-line py-1 pr-3 font-medium">
              {key}
            </th>
            <td className="tabular border-b border-line py-1 break-all">{renderValue(value)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Ordered history of audit entries with the API's actor label shown as-is. */
export function HistoryTimeline({ entries }: { entries: AuditLogEntry[] }) {
  if (entries.length === 0) {
    return <p className="px-4 pb-4 text-sm text-ink-muted">No history recorded.</p>;
  }
  return (
    <ol className="space-y-3 px-4 pb-4">
      {entries.map((entry) => (
        <li key={entry.id} className="border-l-2 border-line pl-3">
          <p className="text-sm font-medium">{labelize(entry.action.toLowerCase())}</p>
          <p className="text-xs text-ink-muted">
            {formatDateTime(entry.created_at)} · {entry.actor_label}
          </p>
          {entry.reason ? <p className="text-sm">Reason: {entry.reason}</p> : null}
        </li>
      ))}
    </ol>
  );
}
