import { Link } from 'react-router';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

import { ChartPanel } from '../../components/charts/ChartPanel';
import {
  CHART_COLORS,
  CHART_INITIAL_SIZE,
  prefersReducedMotion,
} from '../../components/charts/chartUtils';
import { Callout, MetaNotes } from '../../components/common/Callout';
import {
  Card,
  DataTable,
  fieldClass,
  linkClass,
  tdClass,
  tdNumClass,
  thClass,
  thNumClass,
} from '../../components/common/DataTable';
import { PageHeader } from '../../components/common/PageHeader';
import { EmptyState, QueryContent } from '../../components/common/QueryState';
import { StatusBadge } from '../../components/common/StatusBadge';
import { labelize } from '../../components/common/labels';
import { reasonText } from '../../components/common/reasonCodes';
import { useEquity } from '../../lib/api/insights';
import { formatDate } from '../../lib/format';
import { parseBoundedIntegerParam } from '../../lib/url-params';
import { useUpdateParams } from '../../lib/useUpdateParams';
import type { EquityFacility } from '../../types/api';

const LOOKBACK_OPTIONS = [7, 14, 30, 60, 90] as const;
const DEFAULT_LOOKBACK = 30;

function ShareChart({ rows }: { rows: EquityFacility[] }) {
  const animate = !prefersReducedMotion();
  const data = rows.map((row) => ({
    name: row.facility.name,
    share: row.share_of_network_critical_high_pct,
    underserved: row.underserved,
  }));
  return (
    <ChartPanel
      title="Share of network critical and high pairs"
      summary={`Each facility's share of all critical and high stockout-risk pairs in the network, for ${rows.length} facilities. Underserved facilities are marked with an asterisk.`}
      chartHeightClass={data.length > 12 ? 'h-[44rem]' : data.length > 8 ? 'h-[28rem]' : 'h-72'}
      chart={
        <ResponsiveContainer width="100%" height="100%" initialDimension={CHART_INITIAL_SIZE}>
          <BarChart
            data={data.map((d) => ({ ...d, name: d.underserved ? `${d.name} *` : d.name }))}
            layout="vertical"
            margin={{ top: 4, right: 48, bottom: 0, left: 8 }}
          >
            <CartesianGrid stroke={CHART_COLORS.grid} horizontal={false} />
            <XAxis
              type="number"
              unit="%"
              tick={{ fill: CHART_COLORS.ink, fontSize: 11 }}
              domain={[0, 'auto']}
            />
            <YAxis
              type="category"
              dataKey="name"
              width={150}
              tick={{ fill: CHART_COLORS.ink, fontSize: 11 }}
            />
            <Tooltip formatter={(value) => [`${String(value)}%`, 'Share']} />
            <Bar dataKey="share" name="Share (%)" isAnimationActive={animate}>
              {data.map((d) => (
                <Cell
                  key={d.name}
                  fill={d.underserved ? CHART_COLORS.warning : CHART_COLORS.primary}
                />
              ))}
              <LabelList
                dataKey="share"
                position="right"
                fill={CHART_COLORS.ink}
                fontSize={11}
                formatter={(value) => `${String(value)}%`}
              />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      }
      caption="Bars are labelled with their percentage. Amber bars and an asterisk mark underserved facilities."
      table={
        <DataTable caption="Share of network critical and high pairs">
          <thead>
            <tr>
              <th scope="col" className={thClass}>
                Facility
              </th>
              <th scope="col" className={thNumClass}>
                Share (%)
              </th>
              <th scope="col" className={thClass}>
                Underserved
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.facility.id}>
                <td className={tdClass}>{row.facility.name}</td>
                <td className={tdNumClass}>{row.share_of_network_critical_high_pct}</td>
                <td className={tdClass}>{row.underserved ? 'Yes' : 'No'}</td>
              </tr>
            ))}
          </tbody>
        </DataTable>
      }
    />
  );
}

export function EquityPage() {
  const [params, update] = useUpdateParams();
  const lookback = parseBoundedIntegerParam(params.get('lookback_days'), 7, 90, DEFAULT_LOOKBACK);
  const query = useEquity({ lookback_days: lookback });
  const options = LOOKBACK_OPTIONS.includes(lookback as (typeof LOOKBACK_OPTIONS)[number])
    ? [...LOOKBACK_OPTIONS]
    : [...LOOKBACK_OPTIONS, lookback].sort((a, b) => a - b);

  return (
    <div className="space-y-4">
      <PageHeader
        title="Resource Equity"
        description={
          query.data
            ? `How critical supply risk and transfers are distributed across facilities, as of ${formatDate(query.data.meta.as_of)}.`
            : 'How critical supply risk and transfers are distributed across facilities.'
        }
        actions={
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Lookback window
            <select
              value={lookback}
              onChange={(event) =>
                update({
                  lookback_days:
                    event.target.value === String(DEFAULT_LOOKBACK)
                      ? undefined
                      : event.target.value,
                })
              }
              className={fieldClass}
            >
              {options.map((days) => (
                <option key={days} value={days}>
                  {days} days
                </option>
              ))}
            </select>
          </label>
        }
      />
      <Callout title="Diagnostic only">
        This view is diagnostic only — it never changes recommendations, rankings or approvals.
      </Callout>

      <QueryContent
        query={query}
        loadingLabel="Loading resource equity…"
        loadingVariant="page"
        isEmpty={(data) => data.facilities.length === 0}
        empty={<EmptyState title="No facilities to show." />}
      >
        {(data) => (
          <>
            <ShareChart rows={data.facilities} />
            <Card label="Facility equity">
              <h2 className="px-4 pt-3 text-base font-semibold">
                Facilities ({data.lookback_days}-day transfer lookback)
              </h2>
              <DataTable caption="Resource equity per facility" tall>
                <thead>
                  <tr>
                    <th scope="col" className={thClass}>
                      Facility
                    </th>
                    <th scope="col" className={thClass}>
                      Tier
                    </th>
                    <th scope="col" className={thClass}>
                      Region
                    </th>
                    <th scope="col" className={thNumClass}>
                      Critical pairs
                    </th>
                    <th scope="col" className={thNumClass}>
                      High pairs
                    </th>
                    <th scope="col" className={thNumClass}>
                      Share
                    </th>
                    <th scope="col" className={thNumClass}>
                      Received
                    </th>
                    <th scope="col" className={thNumClass}>
                      Sent
                    </th>
                    <th scope="col" className={thNumClass}>
                      Inbound pending
                    </th>
                    <th scope="col" className={thClass}>
                      Status
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {data.facilities.map((row) => (
                    <tr key={row.facility.id}>
                      <td className={tdClass}>
                        <Link
                          to={`/facilities/${encodeURIComponent(row.facility.id)}`}
                          className={linkClass}
                        >
                          {row.facility.name}
                        </Link>
                      </td>
                      <td className={tdClass}>Tier {row.priority_tier}</td>
                      <td className={tdClass}>{labelize(row.region)}</td>
                      <td className={tdNumClass}>{row.critical_pairs}</td>
                      <td className={tdNumClass}>{row.high_pairs}</td>
                      <td className={tdNumClass}>{row.share_of_network_critical_high_pct}%</td>
                      <td className={tdNumClass}>{row.transfers_received}</td>
                      <td className={tdNumClass}>{row.transfers_sent}</td>
                      <td className={tdNumClass}>{row.inbound_pending}</td>
                      <td className={tdClass}>
                        {row.underserved ? (
                          <div className="space-y-1">
                            <StatusBadge tone="warning" label="Underserved" />
                            {row.reason_codes.map((code) => (
                              <p key={code} className="max-w-xs text-xs text-ink-muted">
                                {reasonText(code)}
                              </p>
                            ))}
                          </div>
                        ) : (
                          <span className="text-ink-muted">—</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </DataTable>
            </Card>
            <MetaNotes meta={data.meta} />
          </>
        )}
      </QueryContent>
    </div>
  );
}
