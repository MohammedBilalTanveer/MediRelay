import { Link } from 'react-router';

import {
  linkClass,
  tdClass,
  tdNumClass,
  thClass,
  thNumClass,
} from '../../components/common/DataTable';
import { EmptyState } from '../../components/common/QueryState';
import { RiskBadge } from '../../components/common/RiskBadge';
import { StatusBadge } from '../../components/common/StatusBadge';
import { StockHealthBar, StockHealthLegend } from '../../components/common/StockHealthBar';
import { WidgetPanel } from '../../components/common/WidgetPanel';
import { labelize } from '../../components/common/labels';
import type { DashboardSummary } from '../../types/api';
import { overallStatus } from './filters';
import { actionLinkClass, PanelTable } from './PanelTable';

export function FacilityStockHealthWidget({ data }: { data: DashboardSummary }) {
  const rows = data.facility_health;
  return (
    <WidgetPanel
      title="Facility Stock Health"
      description="Compare medicine risk levels across facilities in the selected network."
      maxBodyHeight="20rem"
      className="h-full"
      footer={<StockHealthLegend />}
    >
      {rows.length === 0 ? (
        <EmptyState title="No facilities to show." />
      ) : (
        <PanelTable caption="Stockout risk per facility">
          <thead>
            <tr>
              <th scope="col" className={thClass}>
                Facility
              </th>
              <th scope="col" className={thClass}>
                Overall status
              </th>
              <th scope="col" className={thClass}>
                Distribution
              </th>
              <th scope="col" className={thNumClass}>
                Critical
              </th>
              <th scope="col" className={thNumClass}>
                High
              </th>
              <th scope="col" className={thClass}>
                View
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              const status = overallStatus(row.risk_counts);
              return (
                <tr key={row.facility.id}>
                  <td className={tdClass}>{row.facility.name}</td>
                  <td className={tdClass}>
                    {status ? (
                      <RiskBadge level={status} />
                    ) : (
                      <StatusBadge tone="neutral" label="Not assessed" />
                    )}
                  </td>
                  <td className={`${tdClass} min-w-28`}>
                    <StockHealthBar counts={row.risk_counts} />
                  </td>
                  <td className={tdNumClass}>{row.risk_counts.critical}</td>
                  <td className={tdNumClass}>{row.risk_counts.high}</td>
                  <td className={tdClass}>
                    <Link
                      to={`/facilities/${encodeURIComponent(row.facility.id)}`}
                      className={linkClass}
                      aria-label={`View ${row.facility.name}`}
                    >
                      View
                    </Link>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </PanelTable>
      )}
    </WidgetPanel>
  );
}

export function RecentActivityWidget({ data }: { data: DashboardSummary }) {
  const rows = data.recent_activity;
  return (
    <WidgetPanel
      title="Recent Activity"
      description="Latest simulated transfers, proposals, resets and inventory events."
      action={
        <Link to="/activity" className={actionLinkClass}>
          View audit trail
        </Link>
      }
      maxBodyHeight="20rem"
      className="h-full"
      footer="Activity is system-wide and read-only; actors are static demo labels."
    >
      {rows.length === 0 ? (
        <EmptyState title="No recent activity." />
      ) : (
        <PanelTable caption="Recent activity">
          <thead>
            <tr>
              <th scope="col" className={thClass}>
                Time
              </th>
              <th scope="col" className={thClass}>
                Action
              </th>
              <th scope="col" className={thClass}>
                Entity
              </th>
              <th scope="col" className={thClass}>
                Demo actor
              </th>
              <th scope="col" className={thClass}>
                Result
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((entry) => {
              const status = entry.after_state?.status;
              return (
                <tr key={entry.id}>
                  <td className={`${tdClass} whitespace-nowrap text-xs`}>
                    <time dateTime={entry.created_at}>
                      {new Date(entry.created_at).toLocaleString('en-GB')}
                    </time>
                  </td>
                  <td className={tdClass}>{labelize(entry.action)}</td>
                  <td className={tdClass}>{labelize(entry.entity_type)}</td>
                  <td className={tdClass}>{entry.actor_label}</td>
                  <td className={tdClass}>
                    {typeof status === 'string' ? labelize(status) : (entry.reason ?? 'Recorded')}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </PanelTable>
      )}
    </WidgetPanel>
  );
}
