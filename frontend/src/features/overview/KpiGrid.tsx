import {
  AlertOctagon,
  Hourglass,
  ClipboardCheck,
  CheckCircle2,
  ShoppingCart,
  TrendingDown,
  Truck,
  Activity,
  type LucideIcon,
} from 'lucide-react';
import { Link } from 'react-router';

import { formatQuantity } from '../../lib/format';
import type { DashboardKpis } from '../../types/api';
import { kpiLinks, type OverviewFilterState } from './filters';

interface CardSpec {
  key: string;
  label: string;
  value: number;
  sub: string;
  to: string;
  icon: LucideIcon;
}

function KpiCard({ card }: { card: CardSpec }) {
  const Icon = card.icon;
  return (
    <Link
      to={card.to}
      className="flex h-full min-w-0 items-start gap-3 rounded-[var(--radius-card)] border border-line bg-surface px-3 py-2.5 shadow-sm hover:bg-surface-muted"
    >
      <span className="rounded-md bg-surface-muted p-2 text-primary-ink">
        <Icon aria-hidden="true" className="size-4" />
      </span>
      <span className="min-w-0">
        <span className="block text-xs font-medium leading-tight text-ink-muted">{card.label}</span>
        <span className="tabular block text-xl font-semibold leading-tight text-ink">
          {formatQuantity(card.value)}
        </span>
        <span className="block text-xs leading-snug text-ink-muted">{card.sub}</span>
      </span>
    </Link>
  );
}

export function KpiGrid({ kpis, filters }: { kpis: DashboardKpis; filters: OverviewFilterState }) {
  const windowText = `Last ${kpis.window_days} days`;
  const pending = kpis.pending_transfer_approvals + kpis.pending_procurement_approvals;
  const cards: CardSpec[] = [
    {
      key: 'critical',
      label: 'Critical Pairs',
      value: kpis.stockout_risk_counts.critical,
      sub: 'Facility–medicine pairs',
      to: kpiLinks.critical(),
      icon: AlertOctagon,
    },
    {
      key: 'high',
      label: 'High-Risk Pairs',
      value: kpis.stockout_risk_counts.high,
      sub: 'Facility–medicine pairs',
      to: kpiLinks.high(),
      icon: TrendingDown,
    },
    {
      key: 'expiry',
      label: 'Expiry Batches at Risk',
      value: kpis.expiry_at_risk_batches,
      sub: 'Batches, not units',
      to: kpiLinks.expiry(),
      icon: Hourglass,
    },
    {
      key: 'pending',
      label: 'Pending Approvals',
      value: pending,
      sub: `${kpis.pending_transfer_approvals} transfers · ${kpis.pending_procurement_approvals} procurement`,
      to: kpiLinks.pending(filters),
      icon: ClipboardCheck,
    },
    {
      key: 'approved',
      label: 'Approved Transfers',
      value: kpis.approved_transfers_in_window,
      sub: windowText,
      to: kpiLinks.approved(filters),
      icon: CheckCircle2,
    },
    {
      key: 'transit',
      label: 'In Transit',
      value: kpis.transfers_in_transit,
      sub: 'Simulated dispatches',
      to: kpiLinks.inTransit(filters),
      icon: Truck,
    },
    {
      key: 'anomalies',
      label: 'Demand Anomalies',
      value: kpis.demand_anomalies_in_window,
      sub: windowText,
      to: kpiLinks.anomalies(filters),
      icon: Activity,
    },
    {
      key: 'procurement',
      label: 'Procurement Actions',
      value: kpis.procurement_actions,
      sub: 'Orders recommended',
      to: kpiLinks.procurement(filters),
      icon: ShoppingCart,
    },
  ];
  return (
    <section
      aria-label="Key figures"
      className="grid grid-cols-1 gap-2.5 min-[480px]:grid-cols-2 lg:grid-cols-4 [&>*]:min-w-0"
    >
      {cards.map((card) => (
        <KpiCard key={card.key} card={card} />
      ))}
    </section>
  );
}
