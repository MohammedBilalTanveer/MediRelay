import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ReferenceLine,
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
import {
  DataTable,
  tdClass,
  tdNumClass,
  thClass,
  thNumClass,
} from '../../components/common/DataTable';
import { labelize } from '../../components/common/labels';
import { formatDate, formatQuantity } from '../../lib/format';
import type { HistoryDay, ISODate, ProjectionDay } from '../../types/api';
import { ChartLegendLabel } from '../../components/common/ChartLegendLabel';

const shortDateFormatter = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  timeZone: 'UTC',
});

function shortDate(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number);
  if (!y || !m || !d) return iso;
  return shortDateFormatter.format(new Date(Date.UTC(y, m - 1, d)));
}

interface HistoryDatum {
  date: string;
  observed: number | null;
  imputed: number | null;
  /** Marker position only (value 0 on the axis); the day has no recorded quantity. */
  missing: number | null;
}

function MissingMark(props: { cx?: number; cy?: number; value?: unknown }) {
  const { cx, cy, value } = props;
  if (cx === undefined || cy === undefined || value === null || value === undefined) return null;
  return (
    <path
      d={`M${cx - 3},${cy - 3} L${cx + 3},${cy + 3} M${cx + 3},${cy - 3} L${cx - 3},${cy + 3}`}
      stroke={CHART_COLORS.critical}
      strokeWidth={1.5}
      fill="none"
    />
  );
}

export function ConsumptionHistoryChart({
  history,
  unit,
}: {
  history: HistoryDay[];
  unit: string;
}) {
  const animate = !prefersReducedMotion();
  const data: HistoryDatum[] = history.map((day) => ({
    date: day.date,
    observed: day.data_status === 'observed' ? day.quantity : null,
    imputed: day.data_status === 'imputed' ? day.quantity : null,
    missing: day.data_status === 'missing' || day.quantity === null ? 0 : null,
  }));
  const counts = {
    observed: history.filter((d) => d.data_status === 'observed').length,
    imputed: history.filter((d) => d.data_status === 'imputed').length,
    missing: history.filter((d) => d.data_status === 'missing').length,
  };
  const first = history[0]?.date;
  const last = history[history.length - 1]?.date;
  const summary = `Daily consumption in ${unit}${
    first && last ? ` from ${formatDate(first)} to ${formatDate(last)}` : ''
  }: ${counts.observed} observed days, ${counts.imputed} imputed days, ${counts.missing} missing days.`;

  return (
    <ChartPanel
      title={`Consumption history (${history.length} days)`}
      summary={summary}
      chart={
        <ResponsiveContainer width="100%" height="100%" initialDimension={CHART_INITIAL_SIZE}>
          <ComposedChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid stroke={CHART_COLORS.grid} vertical={false} />
            <XAxis
              dataKey="date"
              tickFormatter={shortDate}
              minTickGap={24}
              tick={{ fill: CHART_COLORS.ink, fontSize: 11 }}
            />
            <YAxis tick={{ fill: CHART_COLORS.ink, fontSize: 11 }} width={40} />
            <Tooltip labelFormatter={(label) => formatDate(String(label))} />
            <Legend formatter={(value) => <ChartLegendLabel value={value} />} />
            <Bar
              dataKey="observed"
              name="Observed"
              fill={CHART_COLORS.primary}
              isAnimationActive={animate}
            />
            <Bar
              dataKey="imputed"
              name="Imputed (estimated)"
              fill="#ffffff"
              stroke={CHART_COLORS.warning}
              strokeWidth={1.5}
              strokeDasharray="3 2"
              isAnimationActive={animate}
            />
            <Line
              dataKey="missing"
              name="Missing (no value)"
              stroke="none"
              dot={<MissingMark />}
              activeDot={false}
              legendType="cross"
              isAnimationActive={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      }
      caption="Solid bars are observed days, dashed hollow bars are imputed days and × marks on the axis are days with no recorded value."
      table={
        <DataTable caption="Daily consumption history" tall>
          <thead>
            <tr>
              <th scope="col" className={thClass}>
                Date
              </th>
              <th scope="col" className={thNumClass}>
                Consumed ({unit})
              </th>
              <th scope="col" className={thClass}>
                Data status
              </th>
            </tr>
          </thead>
          <tbody>
            {history.map((day) => (
              <tr key={day.date}>
                <td className={tdClass}>{formatDate(day.date)}</td>
                <td className={tdNumClass}>
                  {day.quantity === null ? '—' : formatQuantity(day.quantity)}
                </td>
                <td className={tdClass}>{labelize(day.data_status)}</td>
              </tr>
            ))}
          </tbody>
        </DataTable>
      }
    />
  );
}

function num(value: number): string {
  return value.toFixed(2);
}

export function ProjectionChart({
  projection,
  stockoutDate,
  reorderPoint,
  unit,
}: {
  projection: ProjectionDay[];
  stockoutDate: ISODate | null;
  reorderPoint: number | null;
  unit: string;
}) {
  const animate = !prefersReducedMotion();
  const stockoutInRange = stockoutDate !== null && projection.some((d) => d.date === stockoutDate);
  const summary = `Projected usable stock in ${unit} over ${projection.length} days. ${
    stockoutDate
      ? `Projected stockout date: ${formatDate(stockoutDate)}.`
      : 'No stockout is projected within the horizon.'
  }${reorderPoint !== null ? ` Reorder point: ${formatQuantity(reorderPoint)} ${unit}.` : ''}`;

  return (
    <ChartPanel
      title={`Projected available stock (${projection.length} days)`}
      summary={summary}
      chart={
        <ResponsiveContainer width="100%" height="100%" initialDimension={CHART_INITIAL_SIZE}>
          <ComposedChart data={projection} margin={{ top: 16, right: 12, bottom: 0, left: 0 }}>
            <CartesianGrid stroke={CHART_COLORS.grid} vertical={false} />
            <XAxis
              dataKey="date"
              tickFormatter={shortDate}
              minTickGap={24}
              tick={{ fill: CHART_COLORS.ink, fontSize: 11 }}
            />
            <YAxis tick={{ fill: CHART_COLORS.ink, fontSize: 11 }} width={44} />
            <Tooltip labelFormatter={(label) => formatDate(String(label))} />
            <Legend formatter={(value) => <ChartLegendLabel value={value} />} />
            <Line
              dataKey="closing_available"
              name="Closing available"
              stroke={CHART_COLORS.primary}
              strokeWidth={2}
              dot={false}
              isAnimationActive={animate}
            />
            {reorderPoint !== null ? (
              <ReferenceLine
                y={reorderPoint}
                stroke={CHART_COLORS.warning}
                strokeDasharray="5 4"
                label={{
                  value: 'Reorder point',
                  position: 'insideTopRight',
                  fill: CHART_COLORS.ink,
                  fontSize: 11,
                }}
              />
            ) : null}
            {stockoutInRange ? (
              <ReferenceLine
                x={stockoutDate}
                stroke={CHART_COLORS.critical}
                strokeWidth={2}
                label={{
                  value: 'Projected stockout',
                  position: 'insideTopLeft',
                  fill: CHART_COLORS.critical,
                  fontSize: 11,
                }}
              />
            ) : null}
          </ComposedChart>
        </ResponsiveContainer>
      }
      caption="The solid line is projected closing stock; the red vertical line marks the projected stockout date and the dashed line the reorder point (labelled on the chart)."
      table={
        <DataTable caption="Daily stock projection" tall>
          <thead>
            <tr>
              <th scope="col" className={thClass}>
                Date
              </th>
              <th scope="col" className={thNumClass}>
                Opening
              </th>
              <th scope="col" className={thNumClass}>
                Arrivals
              </th>
              <th scope="col" className={thNumClass}>
                Expired
              </th>
              <th scope="col" className={thNumClass}>
                Consumed
              </th>
              <th scope="col" className={thNumClass}>
                Unmet
              </th>
              <th scope="col" className={thNumClass}>
                Closing
              </th>
            </tr>
          </thead>
          <tbody>
            {projection.map((day) => (
              <tr key={day.date}>
                <td className={tdClass}>{formatDate(day.date)}</td>
                <td className={tdNumClass}>{num(day.opening_available)}</td>
                <td className={tdNumClass}>{num(day.arrivals)}</td>
                <td className={tdNumClass}>{num(day.expired)}</td>
                <td className={tdNumClass}>{num(day.consumed)}</td>
                <td className={tdNumClass}>{num(day.unmet)}</td>
                <td className={tdNumClass}>{num(day.closing_available)}</td>
              </tr>
            ))}
          </tbody>
        </DataTable>
      }
    />
  );
}
