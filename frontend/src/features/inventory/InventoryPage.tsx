import { useState } from 'react';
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
import { FacilityMedicineFilters } from '../../components/common/FacilityMedicineFilters';
import { EnumFilter } from '../../components/common/FilterFields';
import { BatchStatusBadge } from '../../components/common/RiskBadge';
import { SlideOverDrawer } from '../../components/common/SlideOverDrawer';
import { WidgetHeader } from '../../components/common/WidgetPanel';
import { useBatches } from '../../lib/api/inventory';
import { formatDate, formatQuantity } from '../../lib/format';
import {
  parseBoundedIntegerParam,
  parseEnumParam,
  parseOptionalBoundedIntegerParam,
  parseOptionalEnumParam,
} from '../../lib/url-params';
import { batchUsability, describeExpiry, SORT_OPTIONS } from './expiry';
import { BATCH_STATUSES, type BatchRow } from '../../types/api';

import { BatchDrawerBody } from './BatchDrawerBody';
import { useUpdateParams } from '../../lib/useUpdateParams';

const PAGE_SIZE = 25;

const EXPIRY_WINDOWS = [7, 30, 60, 90];
const FILTER_KEYS = [
  'facility_id',
  'medicine_id',
  'status',
  'expiring_within_days',
  'search',
] as const;

const detailsButton =
  'whitespace-nowrap rounded-md border border-line bg-surface px-2.5 py-1 text-sm font-medium text-ink hover:bg-surface-muted';

export function InventoryPage() {
  const [params, update] = useUpdateParams();
  const facilityId = params.get('facility_id') ?? '';
  const medicineId = params.get('medicine_id') ?? '';
  const status = parseOptionalEnumParam(params.get('status'), BATCH_STATUSES);
  const expiring = parseOptionalBoundedIntegerParam(params.get('expiring_within_days'), 0, 3650);
  const search = params.get('search') ?? '';
  const sort = parseEnumParam(
    params.get('sort'),
    SORT_OPTIONS.map((option) => option.value),
    'expires_on',
  );
  const page = parseBoundedIntegerParam(params.get('page'), 1, Number.MAX_SAFE_INTEGER, 1);
  const [selected, setSelected] = useState<BatchRow | null>(null);

  // The API already limits a pharmacist to their own facility, so no client-side filtering.
  const query = useBatches({
    facility_id: facilityId,
    medicine_id: medicineId,
    status,
    expiring_within_days: expiring,
    search,
    sort,
    page,
    page_size: PAGE_SIZE,
  });

  return (
    <div className="min-w-0">
      <PageHeader
        title="Medicine Inventory"
        description="Inspect medicine batches, available quantities, expiry dates and allocation status across facilities."
      />
      <Card label="Inventory batches">
        <div className="border-b border-line px-4 py-3">
          <WidgetHeader
            title="Inventory batches"
            description="Batch-level stock. Quantities are per medicine in its own base unit; free quantity is on hand minus reservations."
          />
        </div>
        <form
          role="search"
          aria-label="Filter inventory"
          onSubmit={(event) => event.preventDefault()}
          className="flex flex-wrap items-end gap-3 border-b border-line bg-surface-subtle p-4"
        >
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Search
            <input
              type="search"
              value={search}
              onChange={(event) => update({ search: event.target.value })}
              placeholder="Batch, medicine or facility"
              className={fieldClass}
            />
          </label>
          <FacilityMedicineFilters
            facilityId={facilityId}
            medicineId={medicineId}
            onChange={update}
          />
          <EnumFilter
            label="Status"
            value={status}
            anyLabel="Any status"
            values={BATCH_STATUSES}
            onChange={(value) => update({ status: value })}
          />
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Expiring within
            <select
              value={expiring}
              onChange={(event) => update({ expiring_within_days: event.target.value })}
              className={fieldClass}
            >
              <option value="">Any time</option>
              {EXPIRY_WINDOWS.map((days) => (
                <option key={days} value={days}>
                  {days} days
                </option>
              ))}
            </select>
          </label>
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Sort by
            <select
              value={sort}
              onChange={(event) => update({ sort: event.target.value })}
              className={fieldClass}
            >
              {SORT_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
          <button
            type="button"
            disabled={!FILTER_KEYS.some((key) => params.get(key))}
            onClick={() => update(Object.fromEntries(FILTER_KEYS.map((key) => [key, ''])))}
            className={`${detailsButton} disabled:cursor-not-allowed disabled:opacity-50`}
          >
            Reset filters
          </button>
          <UpdatingIndicator active={query.isFetching && !query.isPending} />
        </form>

        <QueryContent
          query={query}
          loadingLabel="Loading batches…"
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
              <DataTable caption="Inventory batches">
                <thead>
                  <tr>
                    <th scope="col" className={thClass}>
                      Medicine
                    </th>
                    <th scope="col" className={thClass}>
                      Batch
                    </th>
                    <th scope="col" className={thClass}>
                      Facility
                    </th>
                    <th scope="col" className={thClass}>
                      Expiry
                    </th>
                    <th scope="col" className={thNumClass}>
                      On hand
                    </th>
                    <th scope="col" className={thNumClass}>
                      Reserved
                    </th>
                    <th scope="col" className={thNumClass}>
                      Free
                    </th>
                    <th scope="col" className={thClass}>
                      Status
                    </th>
                    <th scope="col" className={thClass}>
                      Details
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((batch) => (
                    <tr key={batch.id}>
                      <td className={`${tdClass} min-w-40`}>
                        {batch.medicine.name}
                        <span className="block text-xs text-ink-muted">
                          {batch.medicine.strength} · {batch.medicine.base_unit}
                        </span>
                      </td>
                      <th scope="row" className={`${tdClass} whitespace-nowrap text-left`}>
                        <Link to={`/inventory/batches/${batch.id}`} className={linkClass}>
                          {batch.batch_number}
                        </Link>
                      </th>
                      <td className={`${tdClass} min-w-32`}>{batch.facility.name}</td>
                      <td className={`${tdClass} whitespace-nowrap`}>
                        {formatDate(batch.expires_on)}
                        <span className="tabular block text-xs text-ink-muted">
                          {describeExpiry(batch.days_to_expiry)}
                        </span>
                      </td>
                      <td className={tdNumClass}>{formatQuantity(batch.on_hand_quantity)}</td>
                      <td className={tdNumClass}>{formatQuantity(batch.reserved_quantity)}</td>
                      <td className={tdNumClass}>{formatQuantity(batch.available_quantity)}</td>
                      <td className={tdClass}>
                        <BatchStatusBadge status={batch.status} />
                        <span className="block text-xs text-ink-muted">
                          {batchUsability(batch).label}
                        </span>
                      </td>
                      <td className={tdClass}>
                        <button
                          type="button"
                          className={detailsButton}
                          onClick={() => setSelected(batch)}
                        >
                          Details{' '}
                          <span className="sr-only">
                            {' '}
                            for batch {batch.batch_number}, {batch.medicine.name}
                          </span>
                        </button>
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
      {selected ? (
        <SlideOverDrawer
          side="left"
          title={`Batch ${selected.batch_number}`}
          description={`${selected.medicine.name} at ${selected.facility.name}`}
          onClose={() => setSelected(null)}
          footer={
            <Link to={`/inventory/batches/${selected.id}`} className={linkClass}>
              Open full batch page
            </Link>
          }
        >
          <BatchDrawerBody batchId={selected.id} />
        </SlideOverDrawer>
      ) : null}
    </div>
  );
}
