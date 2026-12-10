import { useState } from 'react';
import { Link } from 'react-router';

import { Card, linkClass } from '../../components/common/DataTable';
import { PageHeader } from '../../components/common/PageHeader';
import { Pagination } from '../../components/common/Pagination';
import { EmptyState, QueryContent } from '../../components/common/QueryState';
import { medicineLabel } from '../../components/common/labels';
import { SlideOverDrawer } from '../../components/common/SlideOverDrawer';
import { WidgetHeader } from '../../components/common/WidgetPanel';
import { useProcurementRecommendations } from '../../lib/api/decisions';
import { useFacilities, useMedicines } from '../../lib/api/inventory';
import { formatDate } from '../../lib/format';
import { parseBoundedIntegerParam, parseOptionalEnumParam } from '../../lib/url-params';
import {
  PROCUREMENT_RECOMMENDATION_STATUSES,
  type ProcurementRecommendation,
} from '../../types/api';
import { Breakdown } from './RecommendationBreakdown';
import { RecommendationFilters } from './RecommendationFilters';
import { RecommendationTable } from './RecommendationTable';
import { useUpdateParams } from '../../lib/useUpdateParams';

const PAGE_SIZE = 25;
const EMPTY: never[] = [];

/** Filters read from the URL; a missing or invalid value means "any". */
function readFilters(params: URLSearchParams) {
  return {
    facilityId: params.get('facility_id') ?? '',
    medicineId: params.get('medicine_id') ?? '',
    status: parseOptionalEnumParam(
      params.get('recommendation_status'),
      PROCUREMENT_RECOMMENDATION_STATUSES,
    ),
    supplier: params.get('supplier') ?? '',
    region: params.get('region') ?? '',
    search: params.get('search') ?? '',
  };
}

export function ProcurementPage() {
  const [params, update] = useUpdateParams();
  const filters = readFilters(params);
  const { facilityId, medicineId, status, supplier, region, search } = filters;
  const [selected, setSelected] = useState<ProcurementRecommendation | null>(null);
  const page = parseBoundedIntegerParam(params.get('page'), 1, Number.MAX_SAFE_INTEGER, 1);

  const facilities = useFacilities({ page_size: 100 });
  const medicines = useMedicines({ page_size: 100 });
  const query = useProcurementRecommendations({
    facility_id: facilityId,
    medicine_id: medicineId,
    recommendation_status: status,
    supplier,
    region,
    search,
    page,
    page_size: PAGE_SIZE,
  });

  const asOf = query.data ? ` as of ${formatDate(query.data.meta.as_of)}` : '';

  return (
    <div className="min-w-0">
      <PageHeader
        title="Procurement"
        actions={
          <Link to="/procurement/proposals" className={linkClass}>
            View procurement proposals
          </Link>
        }
        description="Review medicine order requirements after considering stock, inbound supply and supplier lead times."
      />
      <Card label="Procurement recommendations">
        <div className="border-b border-line px-4 py-3">
          <WidgetHeader
            title="Order recommendations"
            description={`Calculated by the API${asOf}. Orders are simulated proposals only.`}
          />
        </div>
        <RecommendationFilters
          values={filters}
          facilities={facilities.data?.items ?? EMPTY}
          medicines={medicines.data?.items ?? EMPTY}
          update={update}
          updating={query.isFetching && !query.isPending}
        />

        <QueryContent
          query={query}
          loadingLabel="Loading recommendations…"
          insetError
          isEmpty={(data) => data.items.length === 0}
          empty={
            <EmptyState
              title="No recommendations match these filters."
              hint="Clear a filter to see more."
            />
          }
        >
          {(data) => (
            <>
              <RecommendationTable items={data.items} onBreakdown={setSelected} />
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
      {selected ? (
        <SlideOverDrawer
          side="right"
          title="Order breakdown"
          description={`${selected.facility.name} · ${medicineLabel(selected.medicine)}`}
          onClose={() => setSelected(null)}
        >
          <Breakdown row={selected} />
        </SlideOverDrawer>
      ) : null}
    </div>
  );
}
