import { Card, fieldClass } from '../../components/common/DataTable';
import { PageHeader } from '../../components/common/PageHeader';
import { Pagination } from '../../components/common/Pagination';
import { EmptyState, QueryContent, UpdatingIndicator } from '../../components/common/QueryState';
import { WidgetHeader } from '../../components/common/WidgetPanel';
import { FacilityMedicineFilters } from '../../components/common/FacilityMedicineFilters';
import { EnumFilter, ResetFiltersButton } from '../../components/common/FilterFields';
import { useStockoutRisks } from '../../lib/api/analytics';
import { parseBoundedIntegerParam, parseOptionalEnumParam } from '../../lib/url-params';
import { DATA_QUALITY_STATUSES, STOCKOUT_RISK_LEVELS } from '../../types/api';
import { formatDate } from '../../lib/format';
import { ForecastsTable } from './ForecastsTable';
import { useUpdateParams } from '../../lib/useUpdateParams';

const PAGE_SIZE = 25;
const FILTER_KEYS = [
  'facility_id',
  'medicine_id',
  'risk_level',
  'data_quality_status',
  'horizon_days',
] as const;

export function StockoutForecastsPage() {
  const [params, update] = useUpdateParams();
  const riskLevel = parseOptionalEnumParam(params.get('risk_level'), STOCKOUT_RISK_LEVELS);
  const dataQualityStatus = parseOptionalEnumParam(
    params.get('data_quality_status'),
    DATA_QUALITY_STATUSES,
  );
  const facilityId = params.get('facility_id') ?? '';
  const medicineId = params.get('medicine_id') ?? '';
  const horizon = parseBoundedIntegerParam(params.get('horizon_days'), 7, 180, 30);
  const page = parseBoundedIntegerParam(params.get('page'), 1, Number.MAX_SAFE_INTEGER, 1);

  const query = useStockoutRisks({
    facility_id: facilityId,
    medicine_id: medicineId,
    risk_level: riskLevel,
    data_quality_status: dataQualityStatus,
    horizon_days: horizon,
    page,
    page_size: PAGE_SIZE,
  });

  const asOf = query.data ? ` as of ${formatDate(query.data.meta.as_of)}` : '';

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
            description={`Calculated by the API${asOf}. Rows are in API priority order; Unknown means the value could not be computed, not zero.`}
          />
        </div>
        <form
          role="search"
          aria-label="Filter forecasts"
          onSubmit={(event) => event.preventDefault()}
          className="grid grid-cols-[repeat(auto-fit,minmax(11rem,1fr))] items-end gap-3 border-b border-line bg-surface-subtle p-4"
        >
          <FacilityMedicineFilters
            facilityId={facilityId}
            medicineId={medicineId}
            onChange={update}
          />
          <EnumFilter
            label="Risk level"
            value={riskLevel}
            anyLabel="All levels"
            values={STOCKOUT_RISK_LEVELS}
            onChange={(value) => update({ risk_level: value })}
          />
          <EnumFilter
            label="Demand data quality"
            value={dataQualityStatus}
            anyLabel="Any quality"
            values={DATA_QUALITY_STATUSES}
            onChange={(value) => update({ data_quality_status: value })}
          />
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
            <ResetFiltersButton keys={FILTER_KEYS} params={params} update={update} />
            <UpdatingIndicator active={query.isFetching && !query.isPending} />
          </div>
        </form>

        <QueryContent
          query={query}
          loadingLabel="Loading forecasts…"
          insetError
          isEmpty={(data) => data.items.length === 0}
          empty={<EmptyState title="No forecasts match these filters." hint="Clear a filter." />}
        >
          {(data) => (
            <>
              <ForecastsTable rows={data.items} caption="Stockout forecasts" />
              <Pagination
                page={data.page}
                pageSize={data.page_size}
                total={data.total}
                onPageChange={(next) => update({ page: String(next) })}
              />
            </>
          )}
        </QueryContent>
      </Card>
    </div>
  );
}
