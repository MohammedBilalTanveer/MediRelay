import { useState } from 'react';
import { Link } from 'react-router';

import {
  linkClass,
  tdClass,
  tdNumClass,
  thClass,
  thNumClass,
} from '../../components/common/DataTable';
import { EmptyState } from '../../components/common/QueryState';
import { EXPIRY_ACTION_TEXT } from '../../components/common/expiryActions';
import { DataQualityBadge, ExpiryRiskBadge, RiskBadge } from '../../components/common/RiskBadge';
import { WidgetPanel } from '../../components/common/WidgetPanel';
import { medicineLabel } from '../../components/common/labels';
import { formatDate, formatQuantity } from '../../lib/format';
import type { DashboardSummary, StockoutRiskRow } from '../../types/api';
import { daysCoverText } from './filters';
import { ExpirySummaryView, RiskDistributionView } from './OverviewCharts';
import { actionLinkClass, PanelTable, ViewToggle } from './PanelTable';

function forecastPath(row: StockoutRiskRow): string {
  return `/forecasts/${encodeURIComponent(row.facility.id)}/${encodeURIComponent(row.medicine.id)}`;
}

function rowKey(row: StockoutRiskRow): string {
  return `${row.facility.id}:${row.medicine.id}`;
}

export function StockoutRisksWidget({ data }: { data: DashboardSummary }) {
  const [view, setView] = useState<'table' | 'chart'>('table');
  const rows = data.critical_items;
  return (
    <WidgetPanel
      title="Critical Stockout Risks"
      description="Facility–medicine pairs with the shortest projected stock cover."
      action={<ViewToggle view={view} onChange={setView} label="Critical Stockout Risks" />}
      maxBodyHeight="20rem"
      className="h-full"
      footer={`${rows.length} pairs shown in API urgency order.`}
    >
      {view === 'chart' ? (
        <RiskDistributionView counts={data.kpis.stockout_risk_counts} />
      ) : rows.length === 0 ? (
        <EmptyState title="No stockout risks in this scope." />
      ) : (
        <PanelTable caption="Critical stockout risks">
          <thead>
            <tr>
              <th scope="col" className={thClass}>
                Facility / Medicine
              </th>
              <th scope="col" className={thNumClass}>
                Usable available
              </th>
              <th scope="col" className={thNumClass}>
                Days cover
              </th>
              <th scope="col" className={thClass}>
                Projected stockout
              </th>
              <th scope="col" className={thClass}>
                Risk
              </th>
              <th scope="col" className={thClass}>
                Details
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={rowKey(row)}>
                <td className={tdClass}>
                  <span className="block font-medium">{row.facility.name}</span>
                  <span className="block text-xs text-ink-muted">
                    {medicineLabel(row.medicine)}
                  </span>
                </td>
                <td className={tdNumClass}>
                  {formatQuantity(row.usable_available_quantity)} {row.medicine.base_unit}
                </td>
                <td className={tdNumClass}>
                  {daysCoverText(row)}
                  {row.data_quality_status !== 'sufficient' && row.days_of_cover !== null ? (
                    <span className="block text-xs text-ink-muted">Limited data</span>
                  ) : null}
                </td>
                <td className={`${tdClass} whitespace-nowrap`}>
                  {row.projected_stockout_date
                    ? formatDate(row.projected_stockout_date)
                    : 'Not projected'}
                </td>
                <td className={tdClass}>
                  <RiskBadge level={row.risk_level} />
                </td>
                <td className={tdClass}>
                  <Link
                    to={forecastPath(row)}
                    className={linkClass}
                    aria-label={`Details: ${row.facility.name}, ${medicineLabel(row.medicine)}`}
                  >
                    Details
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </PanelTable>
      )}
    </WidgetPanel>
  );
}

export function UpcomingExpiryWidget({ data }: { data: DashboardSummary }) {
  const [view, setView] = useState<'table' | 'chart'>('table');
  const rows = data.upcoming_expiry;
  return (
    <WidgetPanel
      title="Upcoming Expiry"
      description="Batches nearing expiry with projected residual stock exposure."
      action={<ViewToggle view={view} onChange={setView} label="Upcoming Expiry" />}
      maxBodyHeight="20rem"
      className="h-full"
      footer={`${rows.length} batches shown of ${data.kpis.expiry_at_risk_batches} at risk (batches, not units).`}
    >
      {view === 'chart' ? (
        <ExpirySummaryView rows={rows} totalAtRisk={data.kpis.expiry_at_risk_batches} />
      ) : rows.length === 0 ? (
        <EmptyState title="No upcoming expiry risks in this scope." />
      ) : (
        <PanelTable caption="Upcoming expiry risks">
          <thead>
            <tr>
              <th scope="col" className={thClass}>
                Batch / Medicine
              </th>
              <th scope="col" className={thClass}>
                Facility
              </th>
              <th scope="col" className={thClass}>
                Expires
              </th>
              <th scope="col" className={thNumClass}>
                Residual
              </th>
              <th scope="col" className={thClass}>
                Risk / action
              </th>
              <th scope="col" className={thClass}>
                Details
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.batch_id}>
                <td className={tdClass}>
                  <span className="block font-medium">{row.batch_number}</span>
                  <span className="block text-xs text-ink-muted">
                    {medicineLabel(row.medicine)}
                  </span>
                </td>
                <td className={tdClass}>{row.facility.name}</td>
                <td className={`${tdClass} whitespace-nowrap`}>
                  {formatDate(row.expires_on)}
                  <span className="block text-xs text-ink-muted">
                    {row.days_to_expiry < 0
                      ? `Expired ${-row.days_to_expiry} days ago`
                      : `In ${row.days_to_expiry} days`}
                  </span>
                </td>
                <td className={tdNumClass}>
                  {row.projected_residual_at_expiry === null
                    ? 'Not assessed'
                    : `${formatQuantity(row.projected_residual_at_expiry)} ${row.medicine.base_unit}`}
                </td>
                <td className={tdClass}>
                  <ExpiryRiskBadge level={row.risk_level} status={row.assessment_status} />
                  <span className="mt-1 block text-xs text-ink-muted">
                    {EXPIRY_ACTION_TEXT[row.recommended_action].label}
                  </span>
                </td>
                <td className={tdClass}>
                  <Link
                    to={`/inventory/batches/${encodeURIComponent(row.batch_id)}`}
                    className={linkClass}
                    aria-label={`Details: batch ${row.batch_number}`}
                  >
                    Details
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </PanelTable>
      )}
    </WidgetPanel>
  );
}

export function CriticalItemsWidget({ rows }: { rows: StockoutRiskRow[] }) {
  return (
    <WidgetPanel
      title="Critical Items"
      description="Most urgent facility–medicine pairs, ordered by risk and projected stockout."
      action={
        <Link to="/forecasts?risk_level=critical" className={actionLinkClass}>
          View all critical items
        </Link>
      }
      maxBodyHeight="20rem"
    >
      {rows.length === 0 ? (
        <EmptyState title="No critical stockout risks." />
      ) : (
        <PanelTable caption="Critical stockout items">
          <thead>
            <tr>
              <th scope="col" className={thClass}>
                Facility
              </th>
              <th scope="col" className={thClass}>
                Medicine
              </th>
              <th scope="col" className={thClass}>
                Risk
              </th>
              <th scope="col" className={thNumClass}>
                Days until stockout
              </th>
              <th scope="col" className={thClass}>
                Stockout date
              </th>
              <th scope="col" className={thClass}>
                Data quality
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={rowKey(row)}>
                <td className={tdClass}>{row.facility.name}</td>
                <td className={tdClass}>
                  <Link to={forecastPath(row)} className={linkClass}>
                    {medicineLabel(row.medicine)}
                  </Link>
                </td>
                <td className={tdClass}>
                  <RiskBadge level={row.risk_level} />
                </td>
                <td className={tdNumClass}>
                  {row.days_until_stockout === null ? 'Unknown' : row.days_until_stockout}
                </td>
                <td className={`${tdClass} whitespace-nowrap`}>
                  {row.projected_stockout_date ? formatDate(row.projected_stockout_date) : '—'}
                </td>
                <td className={tdClass}>
                  <DataQualityBadge status={row.data_quality_status} />
                </td>
              </tr>
            ))}
          </tbody>
        </PanelTable>
      )}
    </WidgetPanel>
  );
}
