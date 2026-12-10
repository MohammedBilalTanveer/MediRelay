import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  Legend,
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
import { STOCKOUT_RISK_LEVELS, type RiskCounts } from '../../types/api';
import { ChartLegendLabel } from '../../components/common/ChartLegendLabel';

/** Baseline vs scenario stockout-risk counts, side by side per level (with a table alternative). */
export function RiskShiftChart({
  baseline,
  scenario,
}: {
  baseline: RiskCounts;
  scenario: RiskCounts;
}) {
  const animate = !prefersReducedMotion();
  const data = STOCKOUT_RISK_LEVELS.map((level) => ({
    name: labelize(level),
    baseline: baseline[level],
    scenario: scenario[level],
  }));
  const summary = `Facility-medicine pairs per stockout risk level, baseline then scenario: ${data
    .map((d) => `${d.name} ${d.baseline} → ${d.scenario}`)
    .join(', ')}.`;

  return (
    <ChartPanel
      title="Risk shift"
      summary={summary}
      caption="Left bar of each pair is the live baseline (grey), right bar is the scenario (blue); every bar is labelled with its count."
      chart={
        <ResponsiveContainer width="100%" height="100%" initialDimension={CHART_INITIAL_SIZE}>
          <BarChart data={data} margin={{ top: 20, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid stroke={CHART_COLORS.grid} vertical={false} />
            <XAxis dataKey="name" tick={{ fill: CHART_COLORS.ink, fontSize: 12 }} />
            <YAxis
              allowDecimals={false}
              tick={{ fill: CHART_COLORS.ink, fontSize: 12 }}
              width={36}
            />
            <Tooltip />
            <Legend
              wrapperStyle={{ fontSize: 12 }}
              formatter={(value) => <ChartLegendLabel value={value} />}
            />
            <Bar
              dataKey="baseline"
              name="Baseline"
              fill={CHART_COLORS.muted}
              isAnimationActive={animate}
            >
              <LabelList dataKey="baseline" position="top" fill={CHART_COLORS.ink} fontSize={11} />
            </Bar>
            <Bar
              dataKey="scenario"
              name="Scenario"
              fill={CHART_COLORS.primary}
              isAnimationActive={animate}
            >
              <LabelList dataKey="scenario" position="top" fill={CHART_COLORS.ink} fontSize={11} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      }
      table={
        <DataTable caption="Risk shift (facility-medicine pairs)">
          <thead>
            <tr>
              <th scope="col" className={thClass}>
                Risk level
              </th>
              <th scope="col" className={thNumClass}>
                Baseline
              </th>
              <th scope="col" className={thNumClass}>
                Scenario
              </th>
            </tr>
          </thead>
          <tbody>
            {data.map((d) => (
              <tr key={d.name}>
                <td className={tdClass}>{d.name}</td>
                <td className={tdNumClass}>{d.baseline}</td>
                <td className={tdNumClass}>{d.scenario}</td>
              </tr>
            ))}
          </tbody>
        </DataTable>
      }
    />
  );
}
