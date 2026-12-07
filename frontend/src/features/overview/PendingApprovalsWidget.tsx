import { Link } from 'react-router';

import { linkClass } from '../../components/common/DataTable';
import { WidgetPanel } from '../../components/common/WidgetPanel';
import { medicineLabel } from '../../components/common/labels';
import { useProposals, useTransfers } from '../../lib/api/workflow';
import type { DashboardKpis } from '../../types/api';
import { actionLinkClass } from './PanelTable';

interface PendingItem {
  key: string;
  kind: 'Transfer' | 'Procurement';
  code: string;
  to: string;
  where: string;
  medicine: string;
  createdAt: string;
}

export function PendingApprovalsWidget({
  kpis,
  facilityId,
  regionScoped,
}: {
  kpis: DashboardKpis;
  facilityId: string;
  /** True when a region (but no facility) is selected: the proposal lists have no region filter. */
  regionScoped: boolean;
}) {
  const transfers = useTransfers({ status: 'proposed', facility_id: facilityId, page_size: 5 });
  const proposals = useProposals({ status: 'proposed', facility_id: facilityId, page_size: 5 });

  const items: PendingItem[] = [
    ...(transfers.data?.items ?? []).map((t): PendingItem => ({
      key: `t-${t.id}`,
      kind: 'Transfer',
      code: t.proposal_code,
      to: `/transfers/${encodeURIComponent(t.id)}`,
      where: `${t.donor.name} → ${t.recipient.name}`,
      medicine: medicineLabel(t.medicine),
      createdAt: t.created_at,
    })),
    ...(proposals.data?.items ?? []).map((p): PendingItem => ({
      key: `p-${p.id}`,
      kind: 'Procurement',
      code: p.proposal_code,
      to: `/procurement/proposals/${encodeURIComponent(p.id)}`,
      where: p.facility.name,
      medicine: medicineLabel(p.medicine),
      createdAt: p.created_at,
    })),
  ]
    .sort((a, b) => b.createdAt.localeCompare(a.createdAt))
    .slice(0, 5);

  const counts: [string, number][] = [
    ['Transfers pending', kpis.pending_transfer_approvals],
    [`Transfers approved (last ${kpis.window_days} days)`, kpis.approved_transfers_in_window],
    ['Transfers in transit (simulated)', kpis.transfers_in_transit],
    ['Procurement proposals pending', kpis.pending_procurement_approvals],
  ];
  const loading = transfers.isPending || proposals.isPending;
  const failed = transfers.isError || proposals.isError;

  return (
    <WidgetPanel
      title="Pending Approvals"
      description="Review transfer and procurement proposals awaiting a decision."
      action={
        <Link to="/transfers?status=proposed" className={actionLinkClass}>
          Review approvals
        </Link>
      }
      maxBodyHeight="24rem"
      className="h-full"
      footer="Approvals are simulated operator actions, not verified-user decisions."
    >
      <dl className="grid grid-cols-1 divide-y divide-line border-b border-line text-sm">
        {counts.map(([label, value]) => (
          <div key={label} className="flex items-baseline justify-between gap-3 px-4 py-1.5">
            <dt className="min-w-0 text-ink-muted">{label}</dt>
            <dd className="tabular font-semibold text-ink">{value}</dd>
          </div>
        ))}
      </dl>
      <h3 className="px-4 pt-3 text-xs font-semibold uppercase tracking-wide text-ink-muted">
        Latest pending proposals
      </h3>
      {regionScoped ? (
        <p className="px-4 pt-1 text-xs text-ink-muted">
          The list is not filtered by region; choose a facility to scope it.
        </p>
      ) : null}
      {loading ? (
        <p className="px-4 py-3 text-sm text-ink-muted">Loading proposals…</p>
      ) : failed ? (
        <p role="alert" className="px-4 py-3 text-sm text-critical-ink">
          Could not load pending proposals.
        </p>
      ) : items.length === 0 ? (
        <p className="px-4 py-3 text-sm text-ink-muted">No pending proposals.</p>
      ) : (
        <ul className="divide-y divide-line">
          {items.map((item) => (
            <li key={item.key} className="px-4 py-2 text-sm">
              <Link to={item.to} className={linkClass}>
                {item.code}
              </Link>
              <span className="ml-2 rounded border border-line px-1.5 text-xs text-ink-muted">
                {item.kind}
              </span>
              <span className="block break-words text-xs text-ink-muted">
                {item.medicine} · {item.where}
              </span>
            </li>
          ))}
        </ul>
      )}
    </WidgetPanel>
  );
}
