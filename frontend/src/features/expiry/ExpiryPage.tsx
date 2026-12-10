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
import { WidgetHeader } from '../../components/common/WidgetPanel';
import { labelize, medicineLabel } from '../../components/common/labels';
import { useFacilities, useMedicines } from '../../lib/api/inventory';
import { ExpiryRiskBadge } from '../../components/common/RiskBadge';
import { useExpiryRisks } from '../../lib/api/analytics';
import { formatDate, formatQuantity } from '../../lib/format';
import {
  parseBoundedIntegerParam,
  parseOptionalEnumParam,
  parseOptionalIntegerParam,
} from '../../lib/url-params';
import {
  DATA_QUALITY_STATUSES,
  EXPIRY_ASSESSMENT_STATUSES,
  EXPIRY_RISK_LEVELS,
  EXPIRY_WINDOWS,
} from '../../types/api';

const PAGE_SIZE = 25;

export function ExpiryPage() {
  const [params, setParams] = useSearchParams();
  const windowDays = parseOptionalIntegerParam(params.get('window_days'), EXPIRY_WINDOWS) || 90;
  const riskLevel = parseOptionalEnumParam(params.get('risk_level'), EXPIRY_RISK_LEVELS);
  const status = parseOptionalEnumParam(
    params.get('assessment_status'),
    EXPIRY_ASSESSMENT_STATUSES,
  );
  const dataQualityStatus = parseOptionalEnumParam(
    params.get('data_quality_status'),
    DATA_QUALITY_STATUSES,
  );
  const facilityId = params.get('facility_id') ?? '';
  const medicineId = params.get('medicine_id') ?? '';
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
  const query = useExpiryRisks({
    facility_id: facilityId,
    medicine_id: medicineId,
    window_days: windowDays,
    risk_level: riskLevel,
    assessment_status: status,
    data_quality_status: dataQualityStatus,
    page,
    page_size: PAGE_SIZE,
  });

  return (
    <div className="min-w-0">
      <PageHeader
        title="Expiry Intelligence"
        description="Project FEFO batch consumption and identify unexpired inventory likely to remain unused."
      />
      <Card label="Expiry risks">
        <div className="border-b border-line px-4 py-3">
          <WidgetHeader
            title="Batches expiring in the window"
            description={
              query.data
                ? `Assessed by the API as of ${formatDate(query.data.meta.as_of)} using chronological FEFO allocation. Not assessed means there was not enough data, not zero residual.`
                : 'Assessed by the API using chronological FEFO allocation. Not assessed means there was not enough data, not zero residual.'
            }
          />
        </div>
        <form
          role="search"
          aria-label="Filter expiry risks"
          onSubmit={(event) => event.preventDefault()}
          className="grid grid-cols-[repeat(auto-fit,minmax(11rem,1fr))] items-end gap-3 border-b border-line bg-surface-subtle p-4"
        >
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Expiry window
            <select
              value={windowDays}
              onChange={(event) => update({ window_days: event.target.value })}
              className={fieldClass}
            >
              {EXPIRY_WINDOWS.map((days) => (
                <option key={days} value={days}>
                  {days} days
                </option>
              ))}
            </select>
          </label>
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
              {EXPIRY_RISK_LEVELS.map((value) => (
                <option key={value} value={value}>
                  {labelize(value)}
                </option>
              ))}
            </select>
          </label>
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Assessment status
            <select
              value={status}
              onChange={(event) => update({ assessment_status: event.target.value })}
              className={fieldClass}
            >
              <option value="">Any status</option>
              {EXPIRY_ASSESSMENT_STATUSES.map((value) => (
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
          <div className="flex items-center gap-3">
            <button
              type="button"
              disabled={
                !(
                  facilityId ||
                  medicineId ||
                  riskLevel ||
                  status ||
                  dataQualityStatus ||
                  params.get('window_days')
                )
              }
              onClick={() =>
                update({
                  facility_id: '',
                  medicine_id: '',
                  risk_level: '',
                  assessment_status: '',
                  data_quality_status: '',
                  window_days: '',
                })
              }
              className="whitespace-nowrap rounded-md border border-line bg-surface px-2.5 py-1.5 text-sm font-medium text-ink hover:bg-surface-muted disabled:cursor-not-allowed disabled:opacity-50"
            >
              Reset filters
            </button>
            <UpdatingIndicator active={query.isFetching && !query.isPending} />
          </div>
        </form>

        <QueryContent
          query={query}
          loadingLabel="Loading expiry risks…"
          insetError
          isEmpty={(data) => data.items.length === 0}
          empty={
            <EmptyState
              title="No batches match these filters."
              hint="Clear a filter or widen the expiry window."
            />
          }
        >
          {(data) => (
            <>
              <DataTable caption="Expiry risks">
                <thead>
                  <tr>
                    <th scope="col" className={thClass}>
                      Medicine / Batch
                    </th>
                    <th scope="col" className={thClass}>
                      Facility
                    </th>
                    <th scope="col" className={thClass}>
                      Expires
                    </th>
                    <th scope="col" className={thNumClass}>
                      Free quantity
                    </th>
                    <th scope="col" className={thNumClass}>
                      Projected consumed
                    </th>
                    <th scope="col" className={thNumClass}>
                      Projected residual
                    </th>
                    <th scope="col" className={thClass}>
                      Risk / status
                    </th>
                    <th scope="col" className={thClass}>
                      Details
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((row) => (
                    <tr key={row.batch_id}>
                      <td className={`${tdClass} min-w-44`}>
                        <div className="font-medium">{medicineLabel(row.medicine)}</div>
                        <Link
                          to={`/inventory/batches/${encodeURIComponent(row.batch_id)}`}
                          className={`${linkClass} text-xs`}
                        >
                          {row.batch_number}
                        </Link>
                      </td>
                      <td className={`${tdClass} min-w-32`}>{row.facility.name}</td>
                      <td className={`${tdClass} whitespace-nowrap`}>
                        {formatDate(row.expires_on)}
                        <span className="tabular block text-xs text-ink-muted">
                          {row.days_to_expiry < 0
                            ? `expired ${-row.days_to_expiry} d ago`
                            : `in ${row.days_to_expiry} d`}
                        </span>
                      </td>
                      <td className={tdNumClass}>
                        {formatQuantity(row.available_quantity)} {row.medicine.base_unit}
                      </td>
                      <td className={tdNumClass}>
                        {row.projected_consumed_before_expiry === null
                          ? 'Not assessed'
                          : formatQuantity(row.projected_consumed_before_expiry)}
                      </td>
                      <td className={tdNumClass}>
                        {row.projected_residual_at_expiry === null
                          ? 'Not assessed'
                          : formatQuantity(row.projected_residual_at_expiry)}
                      </td>
                      <td className={tdClass}>
                        <ExpiryRiskBadge level={row.risk_level} status={row.assessment_status} />
                      </td>
                      <td className={tdClass}>
                        <Link
                          to={`/redistribution/batch/${encodeURIComponent(row.batch_id)}`}
                          className={linkClass}
                        >
                          Who can use this batch?
                          <span className="sr-only"> Batch {row.batch_number}</span>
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
                onPageChange={(next) => update({ page: String(next) })}
              />
            </>
          )}
        </QueryContent>
      </Card>
    </div>
  );
}
