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

type Tone = 'critical' | 'warning' | 'primary' | 'teal' | 'success' | 'neutral';

interface CardSpec {
  key: string;
  label: string;
  value: number;
  sub: string;
  to: string;
  icon: LucideIcon;
  /** Semantic tone. Risk tones (critical/warning) apply only while the count is above zero. */
  tone: Tone;
}

/** Literal class strings per tone (Tailwind needs complete class names at build time). */
const TONE_CLASS: Record<Tone, { bar: string; icon: string; hover: string }> = {
  critical: {
    bar: 'bg-critical',
    icon: 'bg-critical/10 text-critical-ink',
    hover: 'hover:border-critical/45',
  },
  warning: {
    bar: 'bg-warning',
    icon: 'bg-warning/12 text-warning-ink',
    hover: 'hover:border-warning/50',
  },
  primary: {
    bar: 'bg-primary',
    icon: 'bg-primary/10 text-primary-ink',
    hover: 'hover:border-primary/45',
  },
  teal: {
    bar: 'bg-secondary',
    icon: 'bg-secondary/12 text-secondary-ink',
    hover: 'hover:border-secondary/50',
  },
  success: {
    bar: 'bg-success',
    icon: 'bg-success/12 text-success-ink',
    hover: 'hover:border-success/50',
  },
  neutral: {
    bar: 'bg-line-strong',
    icon: 'bg-surface-muted text-ink-muted',
    hover: 'hover:border-line-strong',
  },
};

function effectiveTone(card: CardSpec): Tone {
  const isRisk = card.tone === 'critical' || card.tone === 'warning';
  return isRisk && card.value === 0 ? 'neutral' : card.tone;
}

function KpiCard({ card }: { card: CardSpec }) {
  const Icon = card.icon;
  const tone = TONE_CLASS[effectiveTone(card)];
  return (
    <Link
      to={card.to}
      className={`group relative flex h-full min-w-0 flex-col gap-2 overflow-hidden rounded-[var(--radius-card)] border border-line bg-surface py-3.5 pr-4 pl-5 shadow-sm transition-[border-color,box-shadow] hover:shadow-md ${tone.hover}`}
    >
      <span aria-hidden="true" className={`absolute inset-y-0 left-0 w-[3px] ${tone.bar}`} />
      <span className="flex items-start justify-between gap-3">
        <span className="min-w-0 pt-0.5 text-[0.8125rem] leading-snug font-medium text-ink-muted">
          {card.label}
        </span>
        <span
          aria-hidden="true"
          className={`grid size-9 shrink-0 place-items-center rounded-lg ${tone.icon}`}
        >
          <Icon className="size-[1.125rem]" />
        </span>
      </span>
      <span className="tabular block text-[1.875rem] leading-none font-bold tracking-[-0.02em] text-ink">
        {formatQuantity(card.value)}
      </span>
      <span className="block truncate text-xs text-ink-muted">{card.sub}</span>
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
      tone: 'critical',
    },
    {
      key: 'high',
      label: 'High-Risk Pairs',
      value: kpis.stockout_risk_counts.high,
      sub: 'Facility–medicine pairs',
      to: kpiLinks.high(),
      icon: TrendingDown,
      tone: 'warning',
    },
    {
      key: 'expiry',
      label: 'Expiry Batches at Risk',
      value: kpis.expiry_at_risk_batches,
      sub: 'Batches, not units',
      to: kpiLinks.expiry(),
      icon: Hourglass,
      tone: 'warning',
    },
    {
      key: 'pending',
      label: 'Pending Approvals',
      value: pending,
      sub: `${kpis.pending_transfer_approvals} transfers · ${kpis.pending_procurement_approvals} procurement`,
      to: kpiLinks.pending(filters),
      icon: ClipboardCheck,
      tone: 'primary',
    },
    {
      key: 'approved',
      label: 'Approved Transfers',
      value: kpis.approved_transfers_in_window,
      sub: windowText,
      to: kpiLinks.approved(filters),
      icon: CheckCircle2,
      tone: 'success',
    },
    {
      key: 'transit',
      label: 'In Transit',
      value: kpis.transfers_in_transit,
      sub: 'Simulated dispatches',
      to: kpiLinks.inTransit(filters),
      icon: Truck,
      tone: 'teal',
    },
    {
      key: 'anomalies',
      label: 'Demand Anomalies',
      value: kpis.demand_anomalies_in_window,
      sub: windowText,
      to: kpiLinks.anomalies(filters),
      icon: Activity,
      tone: 'primary',
    },
    {
      key: 'procurement',
      label: 'Procurement Actions',
      value: kpis.procurement_actions,
      sub: 'Orders recommended',
      to: kpiLinks.procurement(filters),
      icon: ShoppingCart,
      tone: 'teal',
    },
  ];
  return (
    <section
      aria-label="Key figures"
      className="grid grid-cols-1 gap-3 min-[480px]:grid-cols-2 lg:grid-cols-4 [&>*]:min-w-0"
    >
      {cards.map((card) => (
        <KpiCard key={card.key} card={card} />
      ))}
    </section>
  );
}
