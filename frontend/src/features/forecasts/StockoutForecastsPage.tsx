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
import { labelize } from '../../components/common/labels';
import { useStockoutRisks } from '../../lib/api/analytics';
import {
  DATA_QUALITY_STATUSES,
  STOCKOUT_RISK_LEVELS,
  type DataQualityStatus,
  type StockoutRiskLevel,
} from '../../types/api';
import { formatDate } from '../../lib/format';
import { StockoutTable } from './StockoutTable';

const PAGE_SIZE = 25;

export function StockoutForecastsPage() {
  const [params, setParams] = useSearchParams();
  const riskLevel = params.get('risk_level') ?? '';
  const quality = params.get('data_quality_status') ?? '';
  const rawHorizon = Number(params.get('horizon_days'));
  const horizon = rawHorizon >= 7 && rawHorizon <= 180 ? Math.round(rawHorizon) : 30;
  const page = Math.max(1, Number(params.get('page')) || 1);

  function update(changes: Record<string, string>) {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    if (!('page' in changes)) next.delete('page');
    setParams(next, { replace: true });
  }

  const query = useStockoutRisks({
    risk_level: riskLevel as StockoutRiskLevel | '',
    data_quality_status: quality as DataQualityStatus | '',
    horizon_days: horizon,
    page,
    page_size: PAGE_SIZE,
  });

  return (
    <div>
      <PageHeader
        title="Stockout forecasts"
        description={
          query.data
            ? `Calculated by the API as of ${formatDate(query.data.meta.as_of)}. Rows are in API priority order.`
            : 'Calculated by the API. Rows are in API priority order.'
        }
      />
      <Card label="Stockout forecasts">
        <form
          role="search"
          aria-label="Filter forecasts"
          onSubmit={(event) => event.preventDefault()}
          className="flex flex-wrap items-end gap-3 border-b border-line p-4"
        >
          <label className="flex flex-col gap-1 text-sm font-medium">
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
          <label className="flex flex-col gap-1 text-sm font-medium">
            Data quality
            <select
              value={quality}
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
          <label className="flex flex-col gap-1 text-sm font-medium">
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
          <UpdatingIndicator active={query.isFetching && !query.isPending} />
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
            <StockoutTable rows={query.data.items} caption="Stockout forecasts" />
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
