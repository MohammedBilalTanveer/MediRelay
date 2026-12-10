import { useState } from 'react';
import { Link, useSearchParams } from 'react-router';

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

const PAGE_SIZE = 25;
const EMPTY: never[] = [];

export function ProcurementPage() {
  const [params, setParams] = useSearchParams();
  const facilityId = params.get('facility_id') ?? '';
  const medicineId = params.get('medicine_id') ?? '';
  const status = parseOptionalEnumParam(
    params.get('recommendation_status'),
    PROCUREMENT_RECOMMENDATION_STATUSES,
  );
  const supplier = params.get('supplier') ?? '';
  const region = params.get('region') ?? '';
  const search = params.get('search') ?? '';
  const [selected, setSelected] = useState<ProcurementRecommendation | null>(null);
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
            description={
              query.data
                ? `Calculated by the API as of ${formatDate(query.data.meta.as_of)}. Orders are simulated proposals only.`
                : 'Calculated by the API. Orders are simulated proposals only.'
            }
          />
        </div>
        <RecommendationFilters
          values={{ facilityId, medicineId, status, supplier, region, search }}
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
