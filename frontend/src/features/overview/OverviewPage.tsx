import { useSearchParams } from 'react-router';

import { PageHeader } from '../../components/common/PageHeader';
import { QueryContent } from '../../components/common/QueryState';
import { useDashboardSummary } from '../../lib/api/analytics';
import { useFacilities, useMedicines } from '../../lib/api/inventory';
import { formatDate } from '../../lib/format';
import type { DashboardSummary } from '../../types/api';
import { ConsumptionTrendWidget } from './ConsumptionTrendWidget';
import {
  applyFilterChanges,
  parseFilters,
  scopeFilters,
  scopeSummary,
  trendMedicineId,
  type OverviewFilterState,
} from './filters';
import { FacilityStockHealthWidget, RecentActivityWidget } from './HealthActivityWidgets';
import { KpiGrid } from './KpiGrid';
import { OverviewFilters, type FilterChanges } from './OverviewFilters';
import { PendingApprovalsWidget } from './PendingApprovalsWidget';
import { CriticalItemsWidget, StockoutRisksWidget, UpcomingExpiryWidget } from './RiskWidgets';

const EMPTY: never[] = [];

function OverviewBody({
  data,
  filters,
  trendMedicine,
  scopeLabel,
}: {
  data: DashboardSummary;
  filters: OverviewFilterState;
  trendMedicine: string;
  scopeLabel: string;
}) {
  return (
    <div className="space-y-5">
      <KpiGrid kpis={data.kpis} filters={filters} />

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] [&>*]:min-w-0">
        <PendingApprovalsWidget
          kpis={data.kpis}
          facilityId={filters.facilityId}
          regionScoped={filters.region !== '' && filters.facilityId === ''}
        />
        <ConsumptionTrendWidget
          filters={filters}
          medicineId={trendMedicine}
          scopeLabel={scopeLabel}
        />
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2 [&>*]:min-w-0">
        <StockoutRisksWidget data={data} />
        <UpcomingExpiryWidget data={data} />
      </div>

      <CriticalItemsWidget rows={data.critical_items} />

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2 [&>*]:min-w-0">
        <FacilityStockHealthWidget data={data} />
        <RecentActivityWidget data={data} />
      </div>
    </div>
  );
}

export function OverviewPage() {
  const [params, setParams] = useSearchParams();
  const facilitiesQuery = useFacilities({ page_size: 100 });
  const medicinesQuery = useMedicines({ page_size: 100 });
  const facilities = facilitiesQuery.data?.items ?? EMPTY;
  const medicines = medicinesQuery.data?.items ?? EMPTY;
  const filters = scopeFilters(parseFilters(params), facilities);

  const query = useDashboardSummary({
    region: filters.region || undefined,
    facility_id: filters.facilityId || undefined,
    window_days: filters.windowDays,
  });
  const trendMedicine = trendMedicineId(filters, query.data, medicines);
  const facilityName = facilities.find((f) => f.id === filters.facilityId)?.name;
  const asOf = query.data ? formatDate(query.data.meta.as_of) : undefined;

  return (
    <div>
      <PageHeader
        title="Overview"
        description="Regional supply position. Counts only; units are never summed across medicines."
      />
      <OverviewFilters
        filters={filters}
        effectiveMedicineId={trendMedicine}
        facilities={facilities}
        medicines={medicines}
        onChange={(changes: FilterChanges) =>
          setParams(applyFilterChanges(params, changes), { replace: true })
        }
        onReset={() => setParams(new URLSearchParams(), { replace: true })}
        summary={scopeSummary(filters, facilityName, asOf)}
      />
      <QueryContent query={query} loadingLabel="Loading overview…" loadingVariant="page">
        {(data) => (
          <OverviewBody
            data={data}
            filters={filters}
            trendMedicine={trendMedicine}
            scopeLabel={facilityName ?? (filters.region || 'All regions')}
          />
        )}
      </QueryContent>
    </div>
  );
}
