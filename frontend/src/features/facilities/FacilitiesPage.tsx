import { Link, useSearchParams } from 'react-router';

import {
  Card,
  DataTable,
  fieldClass,
  linkClass,
  tdClass,
  tdNumClass,
  thClass,
  thNumClass,
} from '../../components/common/DataTable';
import { PageHeader } from '../../components/common/PageHeader';
import { Pagination } from '../../components/common/Pagination';
import { EmptyState, QueryContent, UpdatingIndicator } from '../../components/common/QueryState';
import { labelize } from '../../components/common/labels';
import { StockHealthBar, StockHealthLegend } from '../../components/common/StockHealthBar';
import { WidgetHeader } from '../../components/common/WidgetPanel';
import { StatusBadge } from '../../components/common/StatusBadge';
import { useFacilities } from '../../lib/api/inventory';
import { parseBoundedIntegerParam, parseOptionalEnumParam } from '../../lib/url-params';
import {
  FACILITY_STATUSES,
  FACILITY_TYPES,
  STOCKOUT_RISK_LEVELS,
  type FacilitySummary,
} from '../../types/api';

const PAGE_SIZE = 25;

function StockHealthCell({ counts }: { counts: FacilitySummary['risk_counts'] }) {
  if (counts === null) return <StockHealthBar counts={null} />;
  const parts = STOCKOUT_RISK_LEVELS.filter((level) => counts[level] > 0).map(
    (level) => `${counts[level]} ${level}`,
  );
  return (
    <div className="min-w-32 space-y-1">
      <StockHealthBar counts={counts} />
      <div className="tabular text-xs text-ink-muted">
        {parts.length > 0 ? parts.join(' · ') : 'No medicines monitored'}
      </div>
    </div>
  );
}

function monitored(counts: FacilitySummary['risk_counts']): string {
  if (counts === null) return 'Unknown';
  return String(STOCKOUT_RISK_LEVELS.reduce((sum, level) => sum + counts[level], 0));
}

export function FacilitiesPage() {
  const [params, setParams] = useSearchParams();
  const search = params.get('search') ?? '';
  const facilityType = parseOptionalEnumParam(params.get('facility_type'), FACILITY_TYPES);
  const status = parseOptionalEnumParam(params.get('status'), FACILITY_STATUSES);
  const region = params.get('region') ?? '';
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

  // Region options come from the unfiltered facility list; filtering itself is done by the API.
  const allFacilities = useFacilities({ page_size: 100 });
  const regions = Array.from(new Set(allFacilities.data?.items.map((f) => f.region) ?? [])).sort();
  const query = useFacilities({
    search,
    facility_type: facilityType,
    status,
    region,
    page,
    page_size: PAGE_SIZE,
  });

  return (
    <div className="min-w-0">
      <PageHeader
        title="Facilities"
        description="Monitor healthcare facility capacity, medicine availability and stock health across the regional network."
      />
      <Card label="Facilities">
        <div className="space-y-2 border-b border-line px-4 py-3">
          <WidgetHeader
            title="Facility network"
            description="Stock health shows facility-medicine pairs by stockout risk. All locations are synthetic."
          />
          <StockHealthLegend />
        </div>
        <form
          role="search"
          aria-label="Filter facilities"
          onSubmit={(event) => event.preventDefault()}
          className="grid grid-cols-[repeat(auto-fit,minmax(10rem,1fr))] items-end gap-3 border-b border-line bg-surface-subtle p-4"
        >
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Search
            <input
              type="search"
              value={search}
              onChange={(event) => update({ search: event.target.value })}
              placeholder="Name or code"
              className={fieldClass}
            />
          </label>
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Region
            <select
              value={region}
              onChange={(event) => update({ region: event.target.value })}
              className={fieldClass}
            >
              <option value="">All regions</option>
              {regions.map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>
          </label>
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Facility type
            <select
              value={facilityType}
              onChange={(event) => update({ facility_type: event.target.value })}
              className={fieldClass}
            >
              <option value="">Any type</option>
              {FACILITY_TYPES.map((value) => (
                <option key={value} value={value}>
                  {labelize(value)}
                </option>
              ))}
            </select>
          </label>
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Status
            <select
              value={status}
              onChange={(event) => update({ status: event.target.value })}
              className={fieldClass}
            >
              <option value="">Any status</option>
              {FACILITY_STATUSES.map((value) => (
                <option key={value} value={value}>
                  {labelize(value)}
                </option>
              ))}
            </select>
          </label>
          <div className="flex items-center gap-3">
            <button
              type="button"
              disabled={!(search || facilityType || status || region)}
              onClick={() => update({ search: '', facility_type: '', status: '', region: '' })}
              className="whitespace-nowrap rounded-md border border-line bg-surface px-2.5 py-1.5 text-sm font-medium text-ink hover:bg-surface-muted disabled:cursor-not-allowed disabled:opacity-50"
            >
              Reset filters
            </button>
            <UpdatingIndicator active={query.isFetching && !query.isPending} />
          </div>
        </form>

        <QueryContent
          query={query}
          loadingLabel="Loading facilities…"
          insetError
          isEmpty={(data) => data.items.length === 0}
          empty={
            <EmptyState
              title="No facilities match these filters."
              hint="Clear a filter or change the search text."
            />
          }
        >
          {(data) => (
            <>
              <DataTable caption="Facilities">
                <thead>
                  <tr>
                    <th scope="col" className={thClass}>
                      Code
                    </th>
                    <th scope="col" className={thClass}>
                      Name
                    </th>
                    <th scope="col" className={thClass}>
                      Type
                    </th>
                    <th scope="col" className={thClass}>
                      Region
                    </th>
                    <th scope="col" className={thNumClass}>
                      Priority tier
                    </th>
                    <th scope="col" className={thClass}>
                      Cold chain
                    </th>
                    <th scope="col" className={thClass}>
                      Status
                    </th>
                    <th scope="col" className={thClass}>
                      Stock health
                    </th>
                    <th scope="col" className={thNumClass}>
                      Medicines monitored
                    </th>
                    <th scope="col" className={thClass}>
                      Synthetic location
                    </th>
                    <th scope="col" className={thClass}>
                      Actions
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((facility) => (
                    <tr key={facility.id}>
                      <th
                        scope="row"
                        className={`${tdClass} whitespace-nowrap text-left font-medium`}
                      >
                        {facility.code}
                      </th>
                      <td className={`${tdClass} min-w-48`}>
                        <Link to={`/facilities/${facility.id}`} className={linkClass}>
                          {facility.name}
                        </Link>
                      </td>
                      <td className={tdClass}>{labelize(facility.facility_type)}</td>
                      <td className={tdClass}>{facility.region}</td>
                      <td className={tdNumClass}>{facility.priority_tier}</td>
                      <td className={tdClass}>{facility.has_cold_chain_storage ? 'Yes' : 'No'}</td>
                      <td className={tdClass}>
                        <StatusBadge
                          tone={facility.status === 'active' ? 'success' : 'neutral'}
                          label={labelize(facility.status)}
                        />
                      </td>
                      <td className={tdClass}>
                        <StockHealthCell counts={facility.risk_counts} />
                      </td>
                      <td className={tdNumClass}>{monitored(facility.risk_counts)}</td>
                      <td className={`${tdClass} tabular whitespace-nowrap text-xs`}>
                        {facility.latitude.toFixed(2)}, {facility.longitude.toFixed(2)}
                      </td>
                      <td className={`${tdClass} whitespace-nowrap`}>
                        <Link to={`/facilities/${facility.id}`} className={linkClass}>
                          View details <span className="sr-only">for {facility.name}</span>
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </DataTable>
              <Pagination
                page={data.page}
                pageSize={data.page_size}
                total={data.total}
                onPageChange={(next) => update({ page: next > 1 ? String(next) : '' })}
              />
            </>
          )}
        </QueryContent>
      </Card>
    </div>
  );
}
