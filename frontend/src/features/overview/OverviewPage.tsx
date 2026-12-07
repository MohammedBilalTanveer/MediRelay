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

const kpiClass =
  'block rounded-[var(--radius-card)] border border-line bg-surface p-4 shadow-sm hover:bg-surface-muted';

function Kpi({ label, value, to }: { label: string; value: number; to?: string }) {
  const body = (
    <>
      <p className="text-xs font-semibold uppercase tracking-wide text-ink-muted">{label}</p>
      <p className="tabular mt-1 text-2xl font-semibold text-ink">{formatQuantity(value)}</p>
    </>
  );
  return to ? (
    <Link to={to} className={kpiClass}>
      {body}
    </Link>
  ) : (
    <div className={kpiClass.replace('hover:bg-surface-muted', '')}>{body}</div>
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
        <LoadingState label="Loading overview…" />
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

      <section aria-label="Key figures" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Kpi label="Facilities monitored" value={kpis.facilities_monitored} to="/facilities" />
        <Kpi label="Medicines tracked" value={kpis.medicines_tracked} to="/inventory" />
        {STOCKOUT_RISK_LEVELS.map((level) => (
          <Kpi
            key={level}
            label={`Stockout risk: ${labelize(level)}`}
            value={kpis.stockout_risk_counts[level]}
            to={`/forecasts?risk_level=${level}`}
          />
        ))}
        <Kpi
          label="Expiry at-risk batches"
          value={kpis.expiry_at_risk_batches}
          to="/expiry?risk_level=high"
        />
        <Kpi
          label="Pending transfer approvals"
          value={kpis.pending_transfer_approvals}
          to="/transfers?status=proposed"
        />
        <Kpi
          label="Pending procurement approvals"
          value={kpis.pending_procurement_approvals}
          to="/procurement/proposals?status=proposed"
        />
        <Kpi
          label="Transfers in transit"
          value={kpis.transfers_in_transit}
          to="/transfers?status=dispatched_simulated"
        />
      </section>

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
            <DataTable caption="Stockout risk counts per facility">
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
