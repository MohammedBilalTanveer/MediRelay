import { useSearchParams } from 'react-router';
import { Link } from 'react-router';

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
import {
  EmptyState,
  ErrorState,
  LoadingState,
  UpdatingIndicator,
} from '../../components/common/QueryState';
import { labelize } from '../../components/common/labels';
import { RiskBadge } from '../../components/common/RiskBadge';
import { StatusBadge } from '../../components/common/StatusBadge';
import { useFacilities } from '../../lib/api/inventory';
import {
  FACILITY_STATUSES,
  FACILITY_TYPES,
  STOCKOUT_RISK_LEVELS,
  type FacilityStatus,
  type FacilitySummary,
  type FacilityType,
} from '../../types/api';

const PAGE_SIZE = 25;

function RiskCountsCell({ counts }: { counts: FacilitySummary['risk_counts'] }) {
  if (counts === null) return <span className="text-ink-muted">Not assessed</span>;
  return (
    <ul className="flex flex-wrap gap-1" aria-label="Stockout risk counts">
      {STOCKOUT_RISK_LEVELS.map((level) => (
        <li key={level} className="flex items-center gap-1">
          <RiskBadge level={level} />
          <span className="tabular text-xs text-ink-muted">{counts[level]}</span>
        </li>
      ))}
    </ul>
  );
}

export function FacilitiesPage() {
  const [params, setParams] = useSearchParams();
  const search = params.get('search') ?? '';
  const facilityType = params.get('facility_type') ?? '';
  const status = params.get('status') ?? '';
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

  const query = useFacilities({
    search,
    facility_type: facilityType as FacilityType | '',
    status: status as FacilityStatus | '',
    page,
    page_size: PAGE_SIZE,
  });

  return (
    <div>
      <PageHeader
        title="Facilities"
        description="Hospitals, clinics and stores in the regional network. All locations are synthetic."
      />
      <Card label="Facilities">
        <form
          role="search"
          aria-label="Filter facilities"
          onSubmit={(event) => event.preventDefault()}
          className="flex flex-wrap items-end gap-3 border-b border-line p-4"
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
          <UpdatingIndicator active={query.isFetching && !query.isPending} />
        </form>

        {query.isPending ? (
          <LoadingState label="Loading facilities…" />
        ) : query.isError ? (
          <div className="p-4">
            <ErrorState error={query.error} onRetry={() => void query.refetch()} />
          </div>
        ) : query.data.items.length === 0 ? (
          <EmptyState
            title="No facilities match these filters."
            hint="Clear a filter or change the search text."
          />
        ) : (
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
                    Stockout risk (medicines)
                  </th>
                </tr>
              </thead>
              <tbody>
                {query.data.items.map((facility) => (
                  <tr key={facility.id} className="hover:bg-surface-muted/50">
                    <th
                      scope="row"
                      className={`${tdClass} whitespace-nowrap text-left font-medium`}
                    >
                      {facility.code}
                    </th>
                    <td className={tdClass}>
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
                      <RiskCountsCell counts={facility.risk_counts} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
            <Pagination
              page={query.data.page}
              pageSize={query.data.page_size}
              total={query.data.total}
              onPageChange={(next) => update({ page: next > 1 ? String(next) : '' })}
            />
          </>
        )}
      </Card>
    </div>
  );
}
