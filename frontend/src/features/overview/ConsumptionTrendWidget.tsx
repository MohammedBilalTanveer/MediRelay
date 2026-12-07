import { useId, useState } from 'react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

import {
  CHART_COLORS,
  CHART_INITIAL_SIZE,
  prefersReducedMotion,
} from '../../components/charts/chartUtils';
import { tdClass, tdNumClass, thClass, thNumClass } from '../../components/common/DataTable';
import { medicineLabel } from '../../components/common/labels';
import { EmptyState, ErrorState, LoadingState } from '../../components/common/QueryState';
import { WidgetPanel } from '../../components/common/WidgetPanel';
import { useConsumptionTrend } from '../../lib/api/analytics';
import { formatDate, formatQuantity } from '../../lib/format';
import type { ConsumptionTrend } from '../../types/api';
import { trendCoverage, type OverviewFilterState } from './filters';
import { PanelTable } from './PanelTable';

function shortDate(iso: string): string {
  return formatDate(iso).replace(/\s\d{4}$/, '');
}

function TrendChart({ trend }: { trend: ConsumptionTrend }) {
  const animate = !prefersReducedMotion();
  const summaryId = useId();
  const cov = trendCoverage(trend);
  const summary = `Daily ${medicineLabel(trend.medicine)} consumption in ${trend.unit}, ${formatDate(
    trend.start_date,
  )} to ${formatDate(trend.end_date)}. ${
    cov.daysWithoutData === 0
      ? 'Every day has reported data.'
      : `${cov.daysWithoutData} of ${cov.totalDays} days have no reported data and appear as gaps.`
  }`;
  return (
    <div className="p-4">
      <p id={summaryId} className="mb-2 text-xs text-ink-muted">
        {summary}
      </p>
      <div
        role="img"
        aria-label="Consumption trend chart"
        aria-describedby={summaryId}
        className="h-56 w-full min-w-0"
      >
        <ResponsiveContainer width="100%" height="100%" initialDimension={CHART_INITIAL_SIZE}>
          <LineChart data={trend.points} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid stroke={CHART_COLORS.grid} vertical={false} />
            <XAxis
              dataKey="date"
              tickFormatter={shortDate}
              minTickGap={24}
              tick={{ fill: CHART_COLORS.ink, fontSize: 12 }}
            />
            <YAxis
              width={56}
              tick={{ fill: CHART_COLORS.ink, fontSize: 12 }}
              label={{
                value: trend.unit,
                angle: -90,
                position: 'insideLeft',
                fill: CHART_COLORS.ink,
                fontSize: 12,
              }}
            />
            <Tooltip
              labelFormatter={(label) => formatDate(String(label))}
              formatter={(value) => [
                value === null || value === undefined
                  ? 'No data reported'
                  : `${formatQuantity(Number(value))} ${trend.unit}`,
                'Consumption',
              ]}
            />
            <Line
              type="monotone"
              dataKey="quantity"
              name="Consumption"
              stroke={CHART_COLORS.primary}
              strokeWidth={2}
              dot={{ r: 2 }}
              connectNulls={false}
              isAnimationActive={animate}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

function TrendTable({ trend }: { trend: ConsumptionTrend }) {
  return (
    <PanelTable caption="Daily consumption trend">
      <thead>
        <tr>
          <th scope="col" className={thClass}>
            Date
          </th>
          <th scope="col" className={thNumClass}>
            Consumption ({trend.unit})
          </th>
          <th scope="col" className={thNumClass}>
            Facilities reporting
          </th>
          <th scope="col" className={thNumClass}>
            Facilities missing
          </th>
        </tr>
      </thead>
      <tbody>
        {trend.points.map((p) => (
          <tr key={p.date}>
            <td className={tdClass}>{formatDate(p.date)}</td>
            <td className={tdNumClass}>
              {p.quantity === null ? 'No data' : `${formatQuantity(p.quantity)} ${trend.unit}`}
            </td>
            <td className={tdNumClass}>{p.facilities_reported}</td>
            <td className={tdNumClass}>{p.facilities_missing}</td>
          </tr>
        ))}
      </tbody>
    </PanelTable>
  );
}

export function ConsumptionTrendWidget({
  filters,
  medicineId,
  scopeLabel,
}: {
  filters: OverviewFilterState;
  medicineId: string;
  scopeLabel: string;
}) {
  const [asTable, setAsTable] = useState(false);
  const query = useConsumptionTrend({
    medicine_id: medicineId,
    region: filters.region || undefined,
    facility_id: filters.facilityId || undefined,
    window_days: filters.windowDays,
  });
  const trend = query.data;
  const cov = trend ? trendCoverage(trend) : null;

  let body;
  if (medicineId === '') {
    body = <EmptyState title="No medicine selected." hint="Choose a trend medicine above." />;
  } else if (query.isPending) {
    body = <LoadingState label="Loading consumption trend…" variant="panel" />;
  } else if (query.isError) {
    body = <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  } else if (trend && trend.points.every((p) => p.quantity === null)) {
    body = (
      <EmptyState
        title="No consumption reported in this period."
        hint="No facility in scope reported consumption for this medicine."
      />
    );
  } else if (trend) {
    body = asTable ? <TrendTable trend={trend} /> : <TrendChart trend={trend} />;
  }

  return (
    <WidgetPanel
      title="Consumption Trend"
      description="Track daily usage for the selected medicine across the chosen network."
      action={
        trend ? (
          <button
            type="button"
            aria-pressed={asTable}
            onClick={() => setAsTable((v) => !v)}
            className="rounded-md border border-line bg-surface-raised px-2.5 py-1 text-xs font-medium text-ink hover:bg-surface-muted"
          >
            {asTable ? 'Show as chart' : 'Show as table'}
          </button>
        ) : undefined
      }
      toolbar={
        trend ? (
          <p className="text-xs text-ink-muted">
            {medicineLabel(trend.medicine)} · {scopeLabel} · last {trend.window_days} days · unit:{' '}
            {trend.unit}
            {trend.average_daily_quantity !== null
              ? ` · average ${formatQuantity(trend.average_daily_quantity)} ${trend.unit}/day on reported days`
              : ''}
          </p>
        ) : undefined
      }
      maxBodyHeight="24rem"
      className="h-full"
      footer={
        cov && trend && cov.daysWithMissing > 0
          ? `Reporting coverage: on ${cov.daysWithMissing} of ${cov.totalDays} days at least one of ${trend.facilities_in_scope} facilities in scope did not report (up to ${cov.maxMissing} missing). ${cov.daysWithoutData} days have no data at all and are shown as gaps, not zero.`
          : trend
            ? `All ${trend.facilities_in_scope} facilities in scope reported on every day.`
            : undefined
      }
    >
      {body}
    </WidgetPanel>
  );
}
