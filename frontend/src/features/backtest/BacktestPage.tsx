import { Link } from 'react-router';

import { Callout, MetaNotes } from '../../components/common/Callout';
import {
  Card,
  DataTable,
  linkClass,
  tdClass,
  tdNumClass,
  thClass,
  thNumClass,
} from '../../components/common/DataTable';
import { FacilityMedicineFilters } from '../../components/common/FacilityMedicineFilters';
import { PageHeader } from '../../components/common/PageHeader';
import { Pagination } from '../../components/common/Pagination';
import {
  EmptyState,
  ErrorState,
  LoadingState,
  UpdatingIndicator,
} from '../../components/common/QueryState';
import { useBacktest } from '../../lib/api/insights';
import { formatDate } from '../../lib/format';
import { parseBoundedIntegerParam } from '../../lib/url-params';
import { useUpdateParams } from '../../lib/useUpdateParams';
import type { BacktestMethod, BacktestMethodCode } from '../../types/api';
import { medicineLabel } from '../../components/common/labels';

const PAGE_SIZE = 25;

const METHOD_LABEL: Record<BacktestMethodCode, string> = {
  weighted_30_7: 'Weighted 30/7-day (production)',
  adc_30_only: '30-day average only',
  adc_7_only: '7-day average only',
};

function fmt(value: number | null, suffix = ''): string {
  return value === null ? '—' : `${value.toFixed(2)}${suffix}`;
}

function MethodCard({ method, maxMae }: { method: BacktestMethod; maxMae: number }) {
  const width = method.mae !== null && maxMae > 0 ? Math.max(2, (method.mae / maxMae) * 100) : 0;
  return (
    <li className="rounded-[var(--radius-card)] border border-line bg-surface p-4 shadow-sm">
      <article aria-label={METHOD_LABEL[method.method] ?? method.method}>
        <h3 className="text-sm font-semibold">{METHOD_LABEL[method.method] ?? method.method}</h3>
        <p className="text-xs text-ink-muted">{method.method}</p>
        <dl className="mt-3 grid grid-cols-3 gap-3">
          <div>
            <dt className="text-xs font-semibold uppercase tracking-wide text-ink-muted">MAE</dt>
            <dd className="tabular text-lg font-semibold">{fmt(method.mae)}</dd>
          </div>
          <div>
            <dt className="text-xs font-semibold uppercase tracking-wide text-ink-muted">WAPE</dt>
            <dd className="tabular text-lg font-semibold">{fmt(method.wape, '%')}</dd>
          </div>
          <div>
            <dt className="text-xs font-semibold uppercase tracking-wide text-ink-muted">Points</dt>
            <dd className="tabular text-lg font-semibold">{method.evaluated_points}</dd>
          </div>
        </dl>
        <div
          className="mt-3 h-2 rounded bg-surface-muted"
          role="img"
          aria-label={`MAE bar for ${method.method}: ${fmt(method.mae)} (shorter is better)`}
        >
          <div className="h-2 rounded bg-primary" style={{ width: `${width}%` }} />
        </div>
      </article>
    </li>
  );
}

/** " (first to last)" for the forecast origins, or nothing when there are none. */
function originRange(origins: string[]): string {
  const first = origins[0];
  const last = origins.at(-1);
  return first === undefined || last === undefined
    ? ''
    : ` (${formatDate(first)} to ${formatDate(last)})`;
}

export function BacktestPage() {
  const [params, update] = useUpdateParams();
  const facilityId = params.get('facility_id') ?? '';
  const medicineId = params.get('medicine_id') ?? '';
  const page = parseBoundedIntegerParam(params.get('page'), 1, Number.MAX_SAFE_INTEGER, 1);

  const query = useBacktest({
    facility_id: facilityId,
    medicine_id: medicineId,
    page,
    page_size: PAGE_SIZE,
  });

  const data = query.data;
  const maxMae = data ? Math.max(0, ...data.methods.map((m) => m.mae ?? 0)) : 0;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Forecast Accuracy"
        description="Historical forecast error across completed prediction windows. MAE is in medicine units; WAPE is the total absolute error as a percentage of actual consumption. Lower is better."
      />
      <Callout tone="warning" title="Synthetic data only">
        Accuracy is measured on synthetic consumption history. It illustrates how the method is
        evaluated and says nothing about real-world performance.
      </Callout>

      {query.isPending ? (
        <LoadingState label="Loading forecast accuracy…" variant="page" />
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      ) : (
        <>
          {data && data.excluded_pairs > 0 ? (
            <Callout tone="warning" title="Excluded pairs">
              {data.excluded_pairs} facility-medicine pair{data.excluded_pairs === 1 ? '' : 's'}{' '}
              could not be evaluated (insufficient history) and are excluded from these figures.
            </Callout>
          ) : null}
          {data ? (
            <section aria-label="Method comparison">
              <h2 className="mb-2 text-base font-semibold">Method comparison</h2>
              {data.methods.length === 0 ? (
                <EmptyState title="No methods were evaluated." />
              ) : (
                <ul className="grid gap-3 md:grid-cols-3">
                  {data.methods.map((method) => (
                    <MethodCard key={method.method} method={method} maxMae={maxMae} />
                  ))}
                </ul>
              )}
              <p className="mt-2 text-sm text-ink-muted">
                {data.origins.length} forecast origin{data.origins.length === 1 ? '' : 's'}
                {originRange(data.origins)}, {data.horizon_days}-day horizon. MAE is in units of the
                medicine; WAPE is a percentage.
              </p>
            </section>
          ) : null}
        </>
      )}

      <Card label="Per-pair accuracy">
        <form
          role="search"
          aria-label="Filter accuracy"
          onSubmit={(event) => event.preventDefault()}
          className="flex flex-wrap items-end gap-3 border-b border-line bg-surface-subtle p-4"
        >
          <FacilityMedicineFilters
            facilityId={facilityId}
            medicineId={medicineId}
            onChange={update}
          />
          <UpdatingIndicator active={query.isFetching && !query.isPending} />
        </form>
        {data ? (
          data.pairs.length === 0 ? (
            <EmptyState title="No pairs match these filters." />
          ) : (
            <>
              <DataTable caption="Per-pair accuracy of the weighted 30/7 method" tall>
                <thead>
                  <tr>
                    <th scope="col" className={thClass}>
                      Facility
                    </th>
                    <th scope="col" className={thClass}>
                      Medicine
                    </th>
                    <th scope="col" className={thNumClass}>
                      MAE
                    </th>
                    <th scope="col" className={thNumClass}>
                      WAPE
                    </th>
                    <th scope="col" className={thNumClass}>
                      Points
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {data.pairs.map((pair) => (
                    <tr key={`${pair.facility.id}:${pair.medicine.id}`}>
                      <td className={tdClass}>
                        <Link
                          to={`/facilities/${encodeURIComponent(pair.facility.id)}`}
                          className={linkClass}
                        >
                          {pair.facility.name}
                        </Link>
                      </td>
                      <td className={tdClass}>
                        <Link
                          to={`/forecasts/${encodeURIComponent(pair.facility.id)}/${encodeURIComponent(pair.medicine.id)}`}
                          className={linkClass}
                        >
                          {medicineLabel(pair.medicine)}
                        </Link>
                      </td>
                      <td className={tdNumClass}>{fmt(pair.mae)}</td>
                      <td className={tdNumClass}>{fmt(pair.wape, '%')}</td>
                      <td className={tdNumClass}>{pair.evaluated_points}</td>
                    </tr>
                  ))}
                </tbody>
              </DataTable>
              <Pagination
                page={data.page}
                pageSize={data.page_size}
                total={data.total}
                onPageChange={(next) => update({ page: String(next) })}
              />
            </>
          )
        ) : null}
      </Card>

      {data ? <MetaNotes meta={data.meta} /> : null}
    </div>
  );
}
