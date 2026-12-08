import { useSearchParams } from 'react-router';

import { Card, fieldClass } from '../../components/common/DataTable';
import { PageHeader } from '../../components/common/PageHeader';
import { Pagination } from '../../components/common/Pagination';
import {
  EmptyState,
  ErrorState,
  LoadingState,
  UpdatingIndicator,
} from '../../components/common/QueryState';
import { WidgetHeader } from '../../components/common/WidgetPanel';
import { labelize, medicineLabel } from '../../components/common/labels';
import { useFacilities, useMedicines } from '../../lib/api/inventory';
import { useStockoutRisks } from '../../lib/api/analytics';
import { parseBoundedIntegerParam, parseOptionalEnumParam } from '../../lib/url-params';
import { DATA_QUALITY_STATUSES, STOCKOUT_RISK_LEVELS } from '../../types/api';
import { formatDate } from '../../lib/format';
import { ForecastsTable } from './ForecastsTable';

const PAGE_SIZE = 25;

export function StockoutForecastsPage() {
  const [params, setParams] = useSearchParams();
  const riskLevel = parseOptionalEnumParam(params.get('risk_level'), STOCKOUT_RISK_LEVELS);
  const dataQualityStatus = parseOptionalEnumParam(
    params.get('data_quality_status'),
    DATA_QUALITY_STATUSES,
  );
  const facilityId = params.get('facility_id') ?? '';
  const medicineId = params.get('medicine_id') ?? '';
  const horizon = parseBoundedIntegerParam(params.get('horizon_days'), 7, 180, 30);
  const page = parseBoundedIntegerParam(params.get('page'), 1, Number.MAX_SAFE_INTEGER, 1);

  function update(changes: Record<string, string>) {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    if (!('page' in changes)) next.delete('page');
    setParams(next, { replace: true });
  }

  const facilities = useFacilities({ page_size: 100 });
  const medicines = useMedicines({ page_size: 100 });
  const query = useStockoutRisks({
    facility_id: facilityId,
    medicine_id: medicineId,
    risk_level: riskLevel,
    data_quality_status: dataQualityStatus,
    horizon_days: horizon,
    page,
    page_size: PAGE_SIZE,
  });

  return (
    <div className="min-w-0">
      <PageHeader
        title="Stockout Forecasts"
        description="Identify medicine shortages early using consumption history, usable stock and replenishment lead times."
      />
      <Card label="Stockout forecasts">
        <div className="border-b border-line px-4 py-3">
          <WidgetHeader
            title="Facility-medicine stockout risk"
            description={
              query.data
                ? `Calculated by the API as of ${formatDate(query.data.meta.as_of)}. Rows are in API priority order; Unknown means the value could not be computed, not zero.`
                : 'Calculated by the API. Rows are in API priority order; Unknown means the value could not be computed, not zero.'
            }
          />
        </div>
        <form
          role="search"
          aria-label="Filter forecasts"
          onSubmit={(event) => event.preventDefault()}
          className="grid grid-cols-[repeat(auto-fit,minmax(11rem,1fr))] items-end gap-3 border-b border-line bg-surface-subtle p-4"
        >
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Facility
            <select
              value={facilityId}
              onChange={(event) => update({ facility_id: event.target.value })}
              className={fieldClass}
            >
              <option value="">All facilities</option>
              {facilities.data?.items.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name}
                </option>
              ))}
            </select>
          </label>
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Medicine
            <select
              value={medicineId}
              onChange={(event) => update({ medicine_id: event.target.value })}
              className={fieldClass}
            >
              <option value="">All medicines</option>
              {medicines.data?.items.map((m) => (
                <option key={m.id} value={m.id}>
                  {medicineLabel(m)}
                </option>
              ))}
            </select>
          </label>
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Risk level
            <select
              value={riskLevel}
              onChange={(event) => update({ risk_level: event.target.value })}
              className={fieldClass}
            >
              <option value="">All levels</option>
              {STOCKOUT_RISK_LEVELS.map((value) => (
                <option key={value} value={value}>
                  {labelize(value)}
                </option>
              ))}
            </select>
          </label>
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Demand data quality
            <select
              value={dataQualityStatus}
              onChange={(event) => update({ data_quality_status: event.target.value })}
              className={fieldClass}
            >
              <option value="">Any quality</option>
              {DATA_QUALITY_STATUSES.map((value) => (
                <option key={value} value={value}>
                  {labelize(value)}
                </option>
              ))}
            </select>
          </label>
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Horizon (days, 7–180)
            <input
              type="number"
              min={7}
              max={180}
              value={horizon}
              onChange={(event) => {
                const value = Number(event.target.value);
                if (value >= 7 && value <= 180) update({ horizon_days: String(Math.round(value)) });
              }}
              className={`${fieldClass} w-28`}
            />
          </label>
          <div className="flex items-center gap-3">
            <button
              type="button"
              disabled={
                !(
                  facilityId ||
                  medicineId ||
                  riskLevel ||
                  dataQualityStatus ||
                  params.get('horizon_days')
                )
              }
              onClick={() =>
                update({
                  facility_id: '',
                  medicine_id: '',
                  risk_level: '',
                  data_quality_status: '',
                  horizon_days: '',
                })
              }
              className="whitespace-nowrap rounded-md border border-line bg-surface px-2.5 py-1.5 text-sm font-medium text-ink hover:bg-surface-muted disabled:cursor-not-allowed disabled:opacity-50"
            >
              Reset filters
            </button>
            <UpdatingIndicator active={query.isFetching && !query.isPending} />
          </div>
        </form>

        {query.isPending ? (
          <LoadingState label="Loading forecasts…" />
        ) : query.isError ? (
          <div className="p-4">
            <ErrorState error={query.error} onRetry={() => void query.refetch()} />
          </div>
        ) : query.data.items.length === 0 ? (
          <EmptyState title="No forecasts match these filters." hint="Clear a filter." />
        ) : (
          <>
            <ForecastsTable rows={query.data.items} caption="Stockout forecasts" />
            <Pagination
              page={query.data.page}
              pageSize={query.data.page_size}
              total={query.data.total}
              onPageChange={(next) => update({ page: String(next) })}
            />
          </>
        )}
      </Card>
    </div>
  );
}
