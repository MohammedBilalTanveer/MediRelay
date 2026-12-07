import { useId } from 'react';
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

import {
  CHART_COLORS,
  CHART_INITIAL_SIZE,
  prefersReducedMotion,
} from '../../components/charts/chartUtils';
import { tdClass, tdNumClass, thClass, thNumClass } from '../../components/common/DataTable';
import { labelize } from '../../components/common/labels';
import type {
  ExpiryRiskLevel,
  ExpiryRiskRow,
  RiskCounts,
  StockoutRiskLevel,
} from '../../types/api';
import { STOCKOUT_RISK_LEVELS } from '../../types/api';
import { PanelTable } from './PanelTable';

const RISK_FILL: Record<StockoutRiskLevel, string> = {
  critical: CHART_COLORS.critical,
  high: CHART_COLORS.warning,
  medium: CHART_COLORS.primary,
  low: CHART_COLORS.healthy,
  unknown: CHART_COLORS.muted,
};

interface Datum {
  name: string;
  count: number;
  fill: string;
}

function CountBars({ data, valueLabel }: { data: Datum[]; valueLabel: string }) {
  const animate = !prefersReducedMotion();
  return (
    <ResponsiveContainer width="100%" height="100%" initialDimension={CHART_INITIAL_SIZE}>
      <BarChart data={data} margin={{ top: 20, right: 8, bottom: 0, left: 0 }}>
        <CartesianGrid stroke={CHART_COLORS.grid} vertical={false} />
        <XAxis dataKey="name" tick={{ fill: CHART_COLORS.ink, fontSize: 12 }} />
        <YAxis allowDecimals={false} tick={{ fill: CHART_COLORS.ink, fontSize: 12 }} width={32} />
        <Tooltip formatter={(value) => [String(value), valueLabel]} />
        <Bar dataKey="count" name={valueLabel} isAnimationActive={animate}>
          {data.map((entry) => (
            <Cell key={entry.name} fill={entry.fill} />
          ))}
          <LabelList dataKey="count" position="top" fill={CHART_COLORS.ink} fontSize={12} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

/** Described chart plus a visually hidden table with the same values (text alternative). */
function CountChartView({
  title,
  summary,
  data,
  valueLabel,
  caption,
}: {
  title: string;
  summary: string;
  data: Datum[];
  valueLabel: string;
  caption: string;
}) {
  const summaryId = useId();
  return (
    <div className="p-4">
      <p id={summaryId} className="mb-2 text-xs text-ink-muted">
        {summary}
      </p>
      <div
        role="img"
        aria-label={`${title} chart`}
        aria-describedby={summaryId}
        className="h-52 w-full min-w-0"
      >
        <CountBars data={data} valueLabel={valueLabel} />
      </div>
      <p className="mt-2 text-xs text-ink-muted">{caption}</p>
      <div className="sr-only">
        <PanelTable caption={title}>
          <thead>
            <tr>
              <th scope="col" className={thClass}>
                Level
              </th>
              <th scope="col" className={thNumClass}>
                {valueLabel}
              </th>
            </tr>
          </thead>
          <tbody>
            {data.map((d) => (
              <tr key={d.name}>
                <td className={tdClass}>{d.name}</td>
                <td className={tdNumClass}>{d.count}</td>
              </tr>
            ))}
          </tbody>
        </PanelTable>
      </div>
    </div>
  );
}

export function RiskDistributionView({ counts }: { counts: RiskCounts }) {
  const data: Datum[] = STOCKOUT_RISK_LEVELS.map((level) => ({
    name: labelize(level),
    count: counts[level],
    fill: RISK_FILL[level],
  }));
  const summary = `Stockout risk levels across facility-medicine pairs in scope: ${data
    .map((d) => `${d.name} ${d.count}`)
    .join(', ')}.`;
  return (
    <CountChartView
      title="Stockout risk distribution"
      summary={summary}
      data={data}
      valueLabel="Facility-medicine pairs"
      caption="Each bar is labelled with its level and count; counts come from the dashboard summary."
    />
  );
}

const EXPIRY_LEVELS: ExpiryRiskLevel[] = ['high', 'medium', 'low'];
const EXPIRY_FILL: Record<ExpiryRiskLevel | 'not_assessed', string> = {
  high: CHART_COLORS.critical,
  medium: CHART_COLORS.warning,
  low: CHART_COLORS.healthy,
  not_assessed: CHART_COLORS.muted,
};

export function ExpirySummaryView({
  rows,
  totalAtRisk,
}: {
  rows: ExpiryRiskRow[];
  totalAtRisk: number;
}) {
  const data: Datum[] = [
    ...EXPIRY_LEVELS.map((level) => ({
      name: `${labelize(level)} risk`,
      count: rows.filter((row) => row.risk_level === level).length,
      fill: EXPIRY_FILL[level],
    })),
    {
      name: 'Not assessed',
      count: rows.filter((row) => row.risk_level === null).length,
      fill: EXPIRY_FILL.not_assessed,
    },
  ];
  const summary = `${totalAtRisk} batches are at expiry risk in scope. The chart breaks down the ${rows.length} batches in the top upcoming-expiry list: ${data
    .map((d) => `${d.name} ${d.count}`)
    .join(', ')}.`;
  return (
    <CountChartView
      title="Expiry at risk"
      summary={summary}
      data={data}
      valueLabel="Batches"
      caption="Counts cover only the top upcoming-expiry batches returned by the API, not every batch."
    />
  );
}
