import {
  AlertOctagon,
  Boxes,
  Building2,
  ClipboardCheck,
  Hourglass,
  ShoppingCart,
  TrendingDown,
  Truck,
  type LucideIcon,
} from 'lucide-react';
import type { ReactNode } from 'react';
import { Link } from 'react-router';

import {
  Card,
  DataTable,
  linkClass,
  tdClass,
  tdNumClass,
  thClass,
  thNumClass,
} from '../../components/common/DataTable';
import { PageHeader } from '../../components/common/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../../components/common/QueryState';
import { ExpiryRiskBadge } from '../../components/common/RiskBadge';
import { labelize } from '../../components/common/labels';
import { useDashboardSummary } from '../../lib/api/analytics';
import { formatDate, formatQuantity } from '../../lib/format';
import { STOCKOUT_RISK_LEVELS } from '../../types/api';
import { StockoutTable } from '../forecasts/StockoutTable';
import { ExpirySummaryChart, RiskDistributionChart } from './OverviewCharts';

const kpiClass =
  'flex items-center gap-3 rounded-[var(--radius-card)] border border-line bg-surface px-3 py-2.5 shadow-sm';

function Kpi({
  label,
  value,
  to,
  icon: Icon,
}: {
  label: string;
  value: number;
  to?: string;
  icon: LucideIcon;
}) {
  const body = (
    <>
      <span className="rounded-md bg-surface-muted p-2 text-primary-ink">
        <Icon aria-hidden="true" className="size-4" />
      </span>
      <span className="min-w-0">
        <span className="block text-xs font-medium leading-tight text-ink-muted">{label}</span>
        <span className="tabular block text-xl font-semibold leading-tight text-ink">
          {formatQuantity(value)}
        </span>
      </span>
    </>
  );
  return to ? (
    <Link to={to} className={`${kpiClass} hover:bg-surface-muted`}>
      {body}
    </Link>
  ) : (
    <div className={kpiClass}>{body}</div>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Card label={title}>
      <h2 className="px-4 pt-4 text-base font-semibold">{title}</h2>
      {children}
    </Card>
  );
}

export function OverviewPage() {
  const query = useDashboardSummary();

  if (query.isPending) {
    return (
      <div>
        <PageHeader title="Overview" />
        <LoadingState label="Loading overview…" variant="page" />
      </div>
    );
  }
  if (query.isError) {
    return (
      <div>
        <PageHeader title="Overview" />
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      </div>
    );
  }
  const { kpis, meta } = query.data;
  const data = query.data;

  return (
    <div className="space-y-5">
      <PageHeader
        title="Overview"
        description={`Network supply position as of ${formatDate(meta.as_of)}. Counts only; units are never summed across medicines.`}
      />

      <section
        aria-label="Key figures"
        className="grid grid-cols-1 gap-2.5 min-[480px]:grid-cols-2 lg:grid-cols-4"
      >
        <Kpi
          label="Facilities monitored"
          value={kpis.facilities_monitored}
          to="/facilities"
          icon={Building2}
        />
        <Kpi
          label="Medicines tracked"
          value={kpis.medicines_tracked}
          to="/inventory"
          icon={Boxes}
        />
        {(['critical', 'high'] as const).map((level) => (
          <Kpi
            key={level}
            label={`Stockout risk: ${labelize(level)}`}
            value={kpis.stockout_risk_counts[level]}
            to={`/forecasts?risk_level=${level}`}
            icon={level === 'critical' ? AlertOctagon : TrendingDown}
          />
        ))}
        <Kpi
          label="Expiry at-risk batches"
          value={kpis.expiry_at_risk_batches}
          to="/expiry?risk_level=high"
          icon={Hourglass}
        />
        <Kpi
          label="Pending transfer approvals"
          value={kpis.pending_transfer_approvals}
          to="/transfers?status=proposed"
          icon={ClipboardCheck}
        />
        <Kpi
          label="Pending procurement approvals"
          value={kpis.pending_procurement_approvals}
          to="/procurement/proposals?status=proposed"
          icon={ShoppingCart}
        />
        <Kpi
          label="Transfers in transit"
          value={kpis.transfers_in_transit}
          to="/transfers?status=dispatched_simulated"
          icon={Truck}
        />
      </section>

      <div className="grid gap-5 lg:grid-cols-2 [&>*]:min-w-0">
        <RiskDistributionChart counts={kpis.stockout_risk_counts} />
        <ExpirySummaryChart rows={data.upcoming_expiry} totalAtRisk={kpis.expiry_at_risk_batches} />
      </div>

      <Section title="Critical items">
        {data.critical_items.length === 0 ? (
          <EmptyState title="No critical stockout risks." />
        ) : (
          <StockoutTable rows={data.critical_items} caption="Critical stockout items" />
        )}
      </Section>

      <div className="grid gap-5 lg:grid-cols-2 [&>*]:min-w-0">
        <Section title="Facility health">
          {data.facility_health.length === 0 ? (
            <EmptyState title="No facilities to show." />
          ) : (
            <DataTable caption="Stockout risk counts per facility" tall>
              <thead>
                <tr>
                  <th scope="col" className={thClass}>
                    Facility
                  </th>
                  {STOCKOUT_RISK_LEVELS.map((level) => (
                    <th key={level} scope="col" className={thNumClass}>
                      {labelize(level)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.facility_health.map((row) => (
                  <tr key={row.facility.id}>
                    <td className={tdClass}>
                      <Link
                        to={`/facilities/${encodeURIComponent(row.facility.id)}`}
                        className={linkClass}
                      >
                        {row.facility.name}
                      </Link>
                    </td>
                    {STOCKOUT_RISK_LEVELS.map((level) => (
                      <td key={level} className={tdNumClass}>
                        {row.risk_counts[level]}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </DataTable>
          )}
        </Section>

        <Section title="Upcoming expiry">
          {data.upcoming_expiry.length === 0 ? (
            <EmptyState title="No upcoming expiry risks." />
          ) : (
            <DataTable caption="Upcoming expiry risks">
              <thead>
                <tr>
                  <th scope="col" className={thClass}>
                    Batch
                  </th>
                  <th scope="col" className={thClass}>
                    Medicine
                  </th>
                  <th scope="col" className={thClass}>
                    Expires on
                  </th>
                  <th scope="col" className={thNumClass}>
                    Residual at expiry
                  </th>
                  <th scope="col" className={thClass}>
                    Risk
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.upcoming_expiry.map((row) => (
                  <tr key={row.batch_id}>
                    <td className={tdClass}>
                      <Link
                        to={`/inventory/batches/${encodeURIComponent(row.batch_id)}`}
                        className={linkClass}
                      >
                        {row.batch_number}
                      </Link>
                      <span className="block text-xs text-ink-muted">{row.facility.name}</span>
                    </td>
                    <td className={tdClass}>
                      {row.medicine.name} {row.medicine.strength}
                    </td>
                    <td className={tdClass}>{formatDate(row.expires_on)}</td>
                    <td className={tdNumClass}>
                      {row.projected_residual_at_expiry === null
                        ? '—'
                        : formatQuantity(row.projected_residual_at_expiry)}
                    </td>
                    <td className={tdClass}>
                      <ExpiryRiskBadge level={row.risk_level} status={row.assessment_status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          )}
        </Section>
      </div>

      <Section title="Recent activity">
        {data.recent_activity.length === 0 ? (
          <EmptyState title="No recent activity." />
        ) : (
          <ul className="divide-y divide-line">
            {data.recent_activity.map((entry) => (
              <li key={entry.id} className="px-4 py-2 text-sm">
                <span className="font-medium">{entry.actor_label}</span> · {labelize(entry.action)}{' '}
                · {labelize(entry.entity_type)}
                <time dateTime={entry.created_at} className="ml-2 text-xs text-ink-muted">
                  {new Date(entry.created_at).toLocaleString('en-GB')}
                </time>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  );
}
