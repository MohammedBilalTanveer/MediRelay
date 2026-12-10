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
import { EmptyState, QueryContent, UpdatingIndicator } from '../../components/common/QueryState';
import { StatusBadge } from '../../components/common/StatusBadge';
import { useAnomalies } from '../../lib/api/insights';
import { formatDate } from '../../lib/format';
import { parseBoundedIntegerParam } from '../../lib/url-params';
import { useUpdateParams } from '../../lib/useUpdateParams';
import type { AnomalyRow } from '../../types/api';
import { medicineLabel } from '../../components/common/labels';

const PAGE_SIZE = 25;

function AnomalyKind({ row }: { row: AnomalyRow }) {
  return row.robust_z >= 0 ? (
    <StatusBadge tone="warning" label="Spike" />
  ) : (
    <StatusBadge tone="info" label="Drop" />
  );
}

function dateOrDash(value: string | null): string {
  return value ? formatDate(value) : '—';
}

export function AnomaliesPage() {
  const [params, update] = useUpdateParams();
  const facilityId = params.get('facility_id') ?? '';
  const medicineId = params.get('medicine_id') ?? '';
  const page = parseBoundedIntegerParam(params.get('page'), 1, Number.MAX_SAFE_INTEGER, 1);

  const query = useAnomalies({
    facility_id: facilityId,
    medicine_id: medicineId,
    page,
    page_size: PAGE_SIZE,
  });

  return (
    <div className="space-y-4">
      <PageHeader
        title="Demand Anomalies"
        description={
          query.data
            ? `Unusual consumption changes against recent baselines, as of ${formatDate(query.data.meta.as_of)}. Supply signals only, never a clinical diagnosis.`
            : 'Unusual consumption changes against recent baselines. Supply signals only, never a clinical diagnosis.'
        }
      />
      <Callout title="Statistical signal only">
        Anomalies are flagged by a robust statistical rule on recorded consumption. They make no
        clinical inference about why consumption changed and never alter forecasts or
        recommendations.
      </Callout>

      <Card label="Anomalies">
        <form
          role="search"
          aria-label="Filter anomalies"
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

        <QueryContent
          query={query}
          loadingLabel="Loading anomalies…"
          insetError
          isEmpty={(data) => data.items.length === 0}
          empty={
            <EmptyState
              title="No anomalies match these filters."
              hint="Clear a filter, or no unusual consumption was detected."
            />
          }
        >
          {(data) => (
            <>
              <DataTable caption="Consumption anomalies" tall>
                <thead>
                  <tr>
                    <th scope="col" className={thClass}>
                      Date
                    </th>
                    <th scope="col" className={thClass}>
                      Facility
                    </th>
                    <th scope="col" className={thClass}>
                      Medicine
                    </th>
                    <th scope="col" className={thNumClass}>
                      Observed
                    </th>
                    <th scope="col" className={thNumClass}>
                      Baseline median
                    </th>
                    <th scope="col" className={thNumClass}>
                      Robust z
                    </th>
                    <th scope="col" className={thNumClass}>
                      Deviation
                    </th>
                    <th scope="col" className={thClass}>
                      Type
                    </th>
                    <th scope="col" className={thClass}>
                      Stockout date
                    </th>
                    <th scope="col" className={thClass}>
                      Without anomalies
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((row) => (
                    <tr key={`${row.facility.id}:${row.medicine.id}:${row.date}`}>
                      <td className={`${tdClass} whitespace-nowrap`}>{formatDate(row.date)}</td>
                      <td className={tdClass}>
                        <Link
                          to={`/facilities/${encodeURIComponent(row.facility.id)}`}
                          className={linkClass}
                        >
                          {row.facility.name}
                        </Link>
                      </td>
                      <td className={tdClass}>
                        <Link
                          to={`/forecasts/${encodeURIComponent(row.facility.id)}/${encodeURIComponent(row.medicine.id)}`}
                          className={linkClass}
                        >
                          {medicineLabel(row.medicine)}
                        </Link>
                      </td>
                      <td className={tdNumClass}>{row.observed_quantity}</td>
                      <td className={tdNumClass}>{row.baseline_median}</td>
                      <td className={tdNumClass}>{row.robust_z.toFixed(2)}</td>
                      <td className={tdNumClass}>
                        {row.deviation_pct === null ? '—' : `${row.deviation_pct.toFixed(1)}%`}
                      </td>
                      <td className={tdClass}>
                        <AnomalyKind row={row} />
                      </td>
                      <td className={`${tdClass} whitespace-nowrap`}>
                        {dateOrDash(row.projected_stockout_date)}
                      </td>
                      <td className={`${tdClass} whitespace-nowrap`}>
                        {dateOrDash(row.projected_stockout_date_without_anomalies)}
                      </td>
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
          )}
        </QueryContent>
      </Card>

      {query.data ? <MetaNotes meta={query.data.meta} /> : null}
    </div>
  );
}
