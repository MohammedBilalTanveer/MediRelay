import type { ReactNode } from 'react';

import { StatusBadge } from '../../components/common/StatusBadge';
import { reasonText } from '../../components/common/reasonCodes';

/** Small presentational pieces shared by redistribution, recipient-option and procurement views. */

export function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-semibold uppercase tracking-wide text-ink-muted">{label}</dt>
      <dd className="tabular mt-0.5 text-sm text-ink">{children}</dd>
    </div>
  );
}

export function CandidateBadges({
  status,
  isPreventive,
}: {
  status: 'feasible' | 'rejected';
  isPreventive: boolean;
}) {
  return (
    <div className="flex flex-wrap gap-1.5">
      <StatusBadge
        tone={status === 'feasible' ? 'success' : 'critical'}
        label={status === 'feasible' ? 'Feasible' : 'Rejected'}
      />
      {status === 'feasible' ? (
        <StatusBadge
          tone={isPreventive ? 'info' : 'warning'}
          label={isPreventive ? 'Preventive' : 'Arrives after projected stockout'}
        />
      ) : null}
    </div>
  );
}

export function ReasonList({
  codes,
  warnings = [],
}: {
  codes: string[];
  warnings?: { code: string; message: string }[];
}) {
  if (codes.length === 0 && warnings.length === 0) return null;
  return (
    <ul className="list-disc space-y-0.5 pl-5 text-sm">
      {codes.map((code) => (
        <li key={code}>{reasonText(code)}</li>
      ))}
      {warnings.map((warning) => (
        <li key={`w:${warning.code}`}>
          <span className="font-medium">Warning:</span>{' '}
          {warning.message || reasonText(warning.code)}
        </li>
      ))}
    </ul>
  );
}
