import type { ReactNode } from 'react';
import { Link, useParams, useSearchParams } from 'react-router';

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
import { ErrorState, LoadingState } from '../../components/common/QueryState';
import { StatusBadge } from '../../components/common/StatusBadge';
import { DataQualityBadge, RiskBadge } from '../../components/common/RiskBadge';
import { labelize } from '../../components/common/labels';
import { useStockoutDetail } from '../../lib/api/analytics';
import { formatDate, formatQuantity } from '../../lib/format';
import type { HistoryDay } from '../../types/api';

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-semibold uppercase tracking-wide text-ink-muted">{label}</dt>
      <dd className="tabular mt-0.5 text-sm text-ink">{children}</dd>
    </div>
  );
}

function num(value: number | null, digits = 2): string {
  return value === null ? '—' : value.toFixed(digits);
}

function Sparkline({ history }: { history: HistoryDay[] }) {
  const values = history.map((day) => day.quantity ?? 0);
  const max = Math.max(1, ...values);
  const width = 360;
  const height = 48;
  const step = values.length > 1 ? width / (values.length - 1) : width;
  const points = values
    .map(
      (value, index) =>
        `${(index * step).toFixed(1)},${(height - (value / max) * height).toFixed(1)}`,
    )
    .join(' ');
  const first = history[0]?.date;
  const last = history[history.length - 1]?.date;
  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      role="img"
      aria-label={`Daily consumption sparkline, ${history.length} days${
        first && last ? ` from ${formatDate(first)} to ${formatDate(last)}` : ''
      }. Full values are in the table below.`}
      className="h-12 w-full max-w-md text-primary"
    >
      <polyline points={points} fill="none" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}

export function StockoutDetailPage() {
  const { facilityId = '', medicineId = '' } = useParams();
  const [params] = useSearchParams();
  const rawHorizon = Number(params.get('horizon_days'));
  const horizon = rawHorizon >= 7 && rawHorizon <= 180 ? rawHorizon : '';
  const query = useStockoutDetail(facilityId, medicineId, horizon);

  if (query.isPending) return <LoadingState label="Loading forecast…" />;
  if (query.isError) {
    return (
      <div>
        <PageHeader title="Stockout forecast" />
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      </div>
    );
  }
  const d = query.data;
  const unit = d.medicine.base_unit;

  return (
    <div className="space-y-5">
      <p className="text-sm">
        <Link to="/forecasts" className={linkClass}>
          ← Stockout forecasts
        </Link>
      </p>
      <PageHeader
        title={`${d.medicine.name} ${d.medicine.strength} — ${d.facility.name}`}
        description={`As of ${formatDate(d.meta.as_of)} · horizon ${d.horizon_days} days (effective ${d.effective_horizon_days})`}
        actions={
          <div className="flex flex-wrap gap-2">
            <RiskBadge level={d.risk_level} />
            <DataQualityBadge status={d.data_quality_status} />
          </div>
        }
      />

      <nav aria-label="Next steps" className="flex flex-wrap gap-4 text-sm">
        <Link
          to={`/redistribution?facility_id=${encodeURIComponent(d.facility.id)}&medicine_id=${encodeURIComponent(d.medicine.id)}`}
          className={linkClass}
        >
          Find redistribution options
        </Link>
        <Link
          to={`/procurement?facility_id=${encodeURIComponent(d.facility.id)}&medicine_id=${encodeURIComponent(d.medicine.id)}`}
          className={linkClass}
        >
          View procurement recommendation
        </Link>
      </nav>

      <Card label="Explanation">
        <p className="p-4 text-sm">{d.explanation}</p>
        <dl className="grid grid-cols-2 gap-4 border-t border-line p-4 md:grid-cols-4">
          <Fact label="Days of cover">{num(d.days_of_cover)}</Fact>
          <Fact label="Days until stockout">{d.days_until_stockout ?? '—'}</Fact>
          <Fact label="Projected stockout date">
            {d.projected_stockout_date ? formatDate(d.projected_stockout_date) : '—'}
          </Fact>
          <Fact label="Reorder point">
            {d.reorder_point === null ? '—' : `${formatQuantity(d.reorder_point)} ${unit}`}
          </Fact>
          <Fact label="Lead time">
            {d.lead_time_known && d.lead_time_days !== null
              ? `${d.lead_time_days} days`
              : 'Unknown'}
          </Fact>
          <Fact label="Safety buffer">{d.safety_buffer_days} days</Fact>
        </dl>
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card label="Quantities">
          <h2 className="px-4 pt-4 text-base font-semibold">Quantities ({unit})</h2>
          <dl className="grid grid-cols-2 gap-4 p-4">
            <Fact label="On hand total">{formatQuantity(d.quantities.on_hand_total)}</Fact>
            <Fact label="Usable">{formatQuantity(d.quantities.usable_quantity)}</Fact>
            <Fact label="Reserved">{formatQuantity(d.quantities.reserved_quantity)}</Fact>
            <Fact label="Usable available">
              {formatQuantity(d.quantities.usable_available_quantity)}
            </Fact>
            <Fact label="Blocked">{formatQuantity(d.quantities.blocked_quantity)}</Fact>
            <Fact label="Expired">{formatQuantity(d.quantities.expired_quantity)}</Fact>
          </dl>
        </Card>

        <Card label="Demand">
          <h2 className="px-4 pt-4 text-base font-semibold">Demand</h2>
          <dl className="grid grid-cols-2 gap-4 p-4">
            <Fact label="Adjusted ADC">{num(d.demand.adjusted_adc)}</Fact>
            <Fact label="Method">{labelize(d.demand.method)}</Fact>
            <Fact label="ADC 7 / 30 / 90">
              {num(d.demand.adc_7)} / {num(d.demand.adc_30)} / {num(d.demand.adc_90)}
            </Fact>
            <Fact label="Observed days 7 / 30 / 90">
              {d.demand.observed_days_7} / {d.demand.observed_days_30} / {d.demand.observed_days_90}
            </Fact>
            <Fact label="Imputed / missing days (30)">
              {d.demand.imputed_days_30} / {d.demand.missing_days_30}
            </Fact>
            <Fact label="Completeness (30 days)">{num(d.demand.completeness_30 * 100, 0)}%</Fact>
          </dl>
        </Card>
      </div>

      <Card label="Inbound supply">
        <h2 className="px-4 pt-4 text-base font-semibold">Inbound supply</h2>
        {d.inbound.length === 0 ? (
          <p className="p-4 text-sm text-ink-muted">No inbound supply is recorded.</p>
        ) : (
          <DataTable caption="Inbound supply and whether it is counted in the forecast">
            <thead>
              <tr>
                <th scope="col" className={thClass}>
                  Reference
                </th>
                <th scope="col" className={thClass}>
                  Source
                </th>
                <th scope="col" className={thNumClass}>
                  Quantity
                </th>
                <th scope="col" className={thClass}>
                  Expected
                </th>
                <th scope="col" className={thClass}>
                  Status
                </th>
                <th scope="col" className={thClass}>
                  Classification
                </th>
                <th scope="col" className={thClass}>
                  In forecast
                </th>
              </tr>
            </thead>
            <tbody>
              {d.inbound.map((item) => (
                <tr key={`${item.source_type}:${item.source_id}`}>
                  <td className={tdClass}>{item.reference_code}</td>
                  <td className={tdClass}>{labelize(item.source_type)}</td>
                  <td className={tdNumClass}>
                    {formatQuantity(item.quantity)} {unit}
                  </td>
                  <td className={tdClass}>{formatDate(item.expected_arrival_date)}</td>
                  <td className={tdClass}>{labelize(item.status)}</td>
                  <td className={tdClass}>{labelize(item.classification)}</td>
                  <td className={tdClass}>
                    <StatusBadge
                      tone={item.counted ? 'success' : 'neutral'}
                      label={item.counted ? 'Counted' : 'Not counted'}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </DataTable>
        )}
      </Card>

      <Card label="Consumption history">
        <h2 className="px-4 pt-4 text-base font-semibold">
          Consumption history ({d.history.length} days)
        </h2>
        <div className="px-4 pt-2">
          <Sparkline history={d.history} />
        </div>
        <details className="p-4">
          <summary className="cursor-pointer text-sm font-medium text-primary">
            Show history table
          </summary>
          <DataTable caption="Daily consumption history">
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
              {d.history.map((day) => (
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
        </details>
      </Card>

      <Card label="Projection">
        <h2 className="px-4 pt-4 text-base font-semibold">
          Projection ({d.projection.length} days)
        </h2>
        <details className="p-4">
          <summary className="cursor-pointer text-sm font-medium text-primary">
            Show projection table
          </summary>
          <DataTable caption="Daily stock projection">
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
              {d.projection.map((day) => (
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
        </details>
      </Card>

      <Card label="Assumptions and limitations">
        <div className="space-y-3 p-4 text-sm">
          {d.meta.warnings.length > 0 && (
            <div>
              <h2 className="text-base font-semibold">Warnings</h2>
              <ul className="list-disc pl-5">
                {d.meta.warnings.map((w) => (
                  <li key={w.code}>{w.message}</li>
                ))}
              </ul>
            </div>
          )}
          <div>
            <h2 className="text-base font-semibold">Assumptions</h2>
            <ul className="list-disc pl-5">
              {d.meta.assumptions.map((text) => (
                <li key={text}>{text}</li>
              ))}
            </ul>
          </div>
          <div>
            <h2 className="text-base font-semibold">Limitations</h2>
            <ul className="list-disc pl-5">
              {d.meta.limitations.map((text) => (
                <li key={text}>{text}</li>
              ))}
            </ul>
          </div>
          {d.meta.reason_codes.length > 0 && (
            <p className="text-ink-muted">Reason codes: {d.meta.reason_codes.join(', ')}</p>
          )}
          <p className="text-ink-muted">Algorithm {d.meta.algorithm_version}</p>
        </div>
      </Card>
    </div>
  );
}
