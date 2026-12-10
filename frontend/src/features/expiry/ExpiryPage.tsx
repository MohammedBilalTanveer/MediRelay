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
import { EmptyState, QueryContent, UpdatingIndicator } from '../../components/common/QueryState';
import { WidgetHeader } from '../../components/common/WidgetPanel';
import { FacilityMedicineFilters } from '../../components/common/FacilityMedicineFilters';
import { EnumFilter, ResetFiltersButton } from '../../components/common/FilterFields';
import { EXPIRY_ACTION_TEXT } from '../../components/common/expiryActions';
import { medicineLabel } from '../../components/common/labels';
import { ExpiryRiskBadge } from '../../components/common/RiskBadge';
import { useExpiryRisks } from '../../lib/api/analytics';
import { formatDate, formatQuantity } from '../../lib/format';
import {
  parseBoundedIntegerParam,
  parseOptionalEnumParam,
  parseOptionalIntegerParam,
} from '../../lib/url-params';
import { useUpdateParams } from '../../lib/useUpdateParams';
import {
  DATA_QUALITY_STATUSES,
  EXPIRY_ASSESSMENT_STATUSES,
  EXPIRY_RISK_LEVELS,
  EXPIRY_WINDOWS,
  type ExpiryRiskRow,
} from '../../types/api';

const PAGE_SIZE = 25;
const DEFAULT_WINDOW_DAYS = 90;
const FIELD_LABEL = 'flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium';
const METHOD_NOTE =
  'using chronological FEFO allocation. Not assessed means there was not enough data, not zero residual.';

type Update = (changes: Record<string, string | undefined>) => void;

/** Filters read from the URL; invalid values fall back to "any". */
function readFilters(params: URLSearchParams) {
  return {
    windowDays:
      parseOptionalIntegerParam(params.get('window_days'), EXPIRY_WINDOWS) || DEFAULT_WINDOW_DAYS,
    riskLevel: parseOptionalEnumParam(params.get('risk_level'), EXPIRY_RISK_LEVELS),
    status: parseOptionalEnumParam(params.get('assessment_status'), EXPIRY_ASSESSMENT_STATUSES),
    dataQualityStatus: parseOptionalEnumParam(
      params.get('data_quality_status'),
      DATA_QUALITY_STATUSES,
    ),
    facilityId: params.get('facility_id') ?? '',
    medicineId: params.get('medicine_id') ?? '',
    page: parseBoundedIntegerParam(params.get('page'), 1, Number.MAX_SAFE_INTEGER, 1),
  };
}

type Filters = ReturnType<typeof readFilters>;

const FILTER_KEYS = [
  'facility_id',
  'medicine_id',
  'risk_level',
  'assessment_status',
  'data_quality_status',
  'window_days',
] as const;

function ExpiryFilters({
  filters,
  params,
  update,
  fetching,
}: {
  filters: Filters;
  params: URLSearchParams;
  update: Update;
  fetching: boolean;
}) {
  return (
    <form
      role="search"
      aria-label="Filter expiry risks"
      onSubmit={(event) => event.preventDefault()}
      className="grid grid-cols-[repeat(auto-fit,minmax(11rem,1fr))] items-end gap-3 border-b border-line bg-surface-subtle p-4"
    >
      <label className={FIELD_LABEL}>
        Expiry window
        <select
          value={filters.windowDays}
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
      <FacilityMedicineFilters
        facilityId={filters.facilityId}
        medicineId={filters.medicineId}
        onChange={update}
      />
      <EnumFilter
        label="Risk level"
        value={filters.riskLevel}
        anyLabel="All levels"
        values={EXPIRY_RISK_LEVELS}
        onChange={(value) => update({ risk_level: value })}
      />
      <EnumFilter
        label="Assessment status"
        value={filters.status}
        anyLabel="Any status"
        values={EXPIRY_ASSESSMENT_STATUSES}
        onChange={(value) => update({ assessment_status: value })}
      />
      <EnumFilter
        label="Demand data quality"
        value={filters.dataQualityStatus}
        anyLabel="Any quality"
        values={DATA_QUALITY_STATUSES}
        onChange={(value) => update({ data_quality_status: value })}
      />
      <div className="flex items-center gap-3">
        <ResetFiltersButton keys={FILTER_KEYS} params={params} update={update} />
        <UpdatingIndicator active={fetching} />
      </div>
    </form>
  );
}

function notAssessed(value: number | null): string {
  return value === null ? 'Not assessed' : formatQuantity(value);
}

function daysText(days: number): string {
  return days < 0 ? `expired ${-days} d ago` : `in ${days} d`;
}

/** The backend's E7 action, with the recipient search when a transfer is still possible. */
function RecommendedAction({ row }: { row: ExpiryRiskRow }) {
  const text = EXPIRY_ACTION_TEXT[row.recommended_action];
  return (
    <>
      <span className="block font-medium">{text.label}</span>
      <span className="block text-xs text-ink-muted">{text.description}</span>
      {row.recommended_action === 'find_recipient' ? (
        <Link
          to={`/redistribution/batch/${encodeURIComponent(row.batch_id)}`}
          className={`${linkClass} mt-1 inline-block text-sm`}
        >
          Who can use this batch? <span className="sr-only">Batch {row.batch_number}</span>
        </Link>
      ) : null}
    </>
  );
}

function ExpiryRow({ row }: { row: ExpiryRiskRow }) {
  return (
    <tr>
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
        <span className="tabular block text-xs text-ink-muted">{daysText(row.days_to_expiry)}</span>
      </td>
      <td className={tdNumClass}>
        {formatQuantity(row.available_quantity)} {row.medicine.base_unit}
      </td>
      <td className={tdNumClass}>{notAssessed(row.projected_consumed_before_expiry)}</td>
      <td className={tdNumClass}>{notAssessed(row.projected_residual_at_expiry)}</td>
      <td className={tdClass}>
        <ExpiryRiskBadge level={row.risk_level} status={row.assessment_status} />
      </td>
      <td className={`${tdClass} min-w-52`}>
        <RecommendedAction row={row} />
      </td>
    </tr>
  );
}

const COLUMNS: [string, boolean][] = [
  ['Medicine / Batch', false],
  ['Facility', false],
  ['Expires', false],
  ['Free quantity', true],
  ['Projected consumed', true],
  ['Projected residual', true],
  ['Risk / status', false],
  ['Recommended action', false],
];

function ExpiryTable({ rows }: { rows: ExpiryRiskRow[] }) {
  return (
    <DataTable caption="Expiry risks">
      <thead>
        <tr>
          {COLUMNS.map(([label, numeric]) => (
            <th key={label} scope="col" className={numeric ? thNumClass : thClass}>
              {label}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <ExpiryRow key={row.batch_id} row={row} />
        ))}
      </tbody>
    </DataTable>
  );
}

export function ExpiryPage() {
  const [params, update] = useUpdateParams();
  const filters = readFilters(params);
  const query = useExpiryRisks({
    facility_id: filters.facilityId,
    medicine_id: filters.medicineId,
    window_days: filters.windowDays,
    risk_level: filters.riskLevel,
    assessment_status: filters.status,
    data_quality_status: filters.dataQualityStatus,
    page: filters.page,
    page_size: PAGE_SIZE,
  });
  const asOf = query.data ? ` as of ${formatDate(query.data.meta.as_of)}` : '';

  return (
    <div className="min-w-0">
      <PageHeader
        title="Expiry Intelligence"
        description="Project FEFO batch consumption, identify inventory likely to remain unused and see the recommended action for each batch."
      />
      <Card label="Expiry risks">
        <div className="border-b border-line px-4 py-3">
          <WidgetHeader
            title="Batches expiring in the window"
            description={`Assessed by the API${asOf} ${METHOD_NOTE}`}
          />
        </div>
        <ExpiryFilters
          filters={filters}
          params={params}
          update={update}
          fetching={query.isFetching && !query.isPending}
        />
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
              <ExpiryTable rows={data.items} />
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
