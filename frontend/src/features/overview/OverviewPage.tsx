import { useSearchParams } from 'react-router';

import { PageHeader } from '../../components/common/PageHeader';
import { ErrorState, LoadingState } from '../../components/common/QueryState';
import { useDashboardSummary } from '../../lib/api/analytics';
import { useFacilities, useMedicines } from '../../lib/api/inventory';
import { formatDate } from '../../lib/format';
import { ConsumptionTrendWidget } from './ConsumptionTrendWidget';
import { applyFilterChanges, parseFilters, type OverviewFilterState } from './filters';
import { FacilityStockHealthWidget, RecentActivityWidget } from './HealthActivityWidgets';
import { KpiGrid } from './KpiGrid';
import { OverviewFilters, type FilterChanges } from './OverviewFilters';
import { PendingApprovalsWidget } from './PendingApprovalsWidget';
import { CriticalItemsWidget, StockoutRisksWidget, UpcomingExpiryWidget } from './RiskWidgets';

const EMPTY: never[] = [];

export function OverviewPage() {
  const [params, setParams] = useSearchParams();
  const parsed = parseFilters(params);

  const facilitiesQuery = useFacilities({ page_size: 100 });
  const medicinesQuery = useMedicines({ page_size: 100 });
  const facilities = facilitiesQuery.data?.items ?? EMPTY;
  const medicines = medicinesQuery.data?.items ?? EMPTY;

  // A facility that does not belong to the selected region is not a valid scope.
  const facilityValid =
    parsed.facilityId === '' ||
    facilities.length === 0 ||
    facilities.some(
      (f) => f.id === parsed.facilityId && (parsed.region === '' || f.region === parsed.region),
    );
  const filters: OverviewFilterState = facilityValid ? parsed : { ...parsed, facilityId: '' };

  const query = useDashboardSummary({
    region: filters.region || undefined,
    facility_id: filters.facilityId || undefined,
    window_days: filters.windowDays,
  });

  // Trend is per medicine (never "All"): explicit choice, else the top critical item's medicine,
  // else the first medicine.
  const effectiveMedicineId =
    filters.trendMedicineId ||
    (query.data ? (query.data.critical_items[0]?.medicine.id ?? medicines[0]?.id ?? '') : '');

  function update(changes: FilterChanges) {
    setParams(applyFilterChanges(params, changes), { replace: true });
  }
  function reset() {
    setParams(new URLSearchParams(), { replace: true });
  }

  const facilityName = facilities.find((f) => f.id === filters.facilityId)?.name;
  const scopeLabel = facilityName ?? (filters.region || 'All regions');
  const asOf = query.data ? ` · as of ${formatDate(query.data.meta.as_of)}` : '';
  const summary = `Showing ${filters.region || 'all regions'} · ${facilityName ?? 'all facilities'} · last ${filters.windowDays} days${asOf}`;

  return (
    <div>
      <PageHeader
        title="Overview"
        description="Regional supply position. Counts only; units are never summed across medicines."
      />
      <OverviewFilters
        filters={filters}
        effectiveMedicineId={effectiveMedicineId}
        facilities={facilities}
        medicines={medicines}
        onChange={update}
        onReset={reset}
        summary={summary}
      />
      {query.isPending ? (
        <LoadingState label="Loading overview…" variant="page" />
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      ) : (
        <div className="space-y-5">
          <KpiGrid kpis={query.data.kpis} filters={filters} />

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] [&>*]:min-w-0">
            <PendingApprovalsWidget
              kpis={query.data.kpis}
              facilityId={filters.facilityId}
              regionScoped={filters.region !== '' && filters.facilityId === ''}
            />
            <ConsumptionTrendWidget
              filters={filters}
              medicineId={effectiveMedicineId}
              scopeLabel={scopeLabel}
            />
          </div>

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2 [&>*]:min-w-0">
            <StockoutRisksWidget data={query.data} />
            <UpcomingExpiryWidget data={query.data} />
          </div>

          <CriticalItemsWidget rows={query.data.critical_items} />

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2 [&>*]:min-w-0">
            <FacilityStockHealthWidget data={query.data} />
            <RecentActivityWidget data={query.data} />
          </div>
        </div>
      )}
    </div>
  );
}
