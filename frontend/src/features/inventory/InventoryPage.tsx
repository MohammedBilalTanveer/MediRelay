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
import {
  EmptyState,
  ErrorState,
  LoadingState,
  UpdatingIndicator,
} from '../../components/common/QueryState';
import { labelize, medicineLabel } from '../../components/common/labels';
import { BatchStatusBadge } from '../../components/common/RiskBadge';
import { useBatches, useFacilities, useMedicines } from '../../lib/api/inventory';
import { formatDate, formatQuantity } from '../../lib/format';
import { describeExpiry, SORT_OPTIONS } from './expiry';
import { BATCH_STATUSES, type BatchSort, type BatchStatus } from '../../types/api';

const PAGE_SIZE = 25;

const EXPIRY_WINDOWS = [7, 30, 60, 90];

export function InventoryPage() {
  const [params, setParams] = useSearchParams();
  const facilityId = params.get('facility_id') ?? '';
  const medicineId = params.get('medicine_id') ?? '';
  const status = params.get('status') ?? '';
  const expiring = params.get('expiring_within_days') ?? '';
  const search = params.get('search') ?? '';
  const sort = (params.get('sort') ?? 'expires_on') as BatchSort;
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

  // The API already limits a pharmacist to their own facility, so no client-side filtering.
  const facilities = useFacilities({ page_size: 100 });
  const medicines = useMedicines({ page_size: 100 });
  const query = useBatches({
    facility_id: facilityId,
    medicine_id: medicineId,
    status: status as BatchStatus | '',
    expiring_within_days: expiring ? Number(expiring) : '',
    search,
    sort,
    page,
    page_size: PAGE_SIZE,
  });

  return (
    <div>
      <PageHeader
        title="Inventory"
        description="Batch-level stock. Quantities are per medicine in its own base unit."
      />
      <Card label="Inventory batches">
        <form
          role="search"
          aria-label="Filter inventory"
          onSubmit={(event) => event.preventDefault()}
          className="flex flex-wrap items-end gap-3 border-b border-line p-4"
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
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Facility
            <select
              value={facilityId}
              onChange={(event) => update({ facility_id: event.target.value })}
              className={fieldClass}
            >
              <option value="">All facilities</option>
              {facilities.data?.items.map((facility) => (
                <option key={facility.id} value={facility.id}>
                  {facility.name}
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
              {medicines.data?.items.map((medicine) => (
                <option key={medicine.id} value={medicine.id}>
                  {medicineLabel(medicine)}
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
              {BATCH_STATUSES.map((value) => (
                <option key={value} value={value}>
                  {labelize(value)}
                </option>
              ))}
            </select>
          </label>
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
          <UpdatingIndicator active={query.isFetching && !query.isPending} />
        </form>

        {query.isPending ? (
          <LoadingState label="Loading batches…" />
        ) : query.isError ? (
          <div className="p-4">
            <ErrorState error={query.error} onRetry={() => void query.refetch()} />
          </div>
        ) : query.data.items.length === 0 ? (
          <EmptyState
            title="No batches match these filters."
            hint="Clear a filter or widen the expiry window."
          />
        ) : (
          <>
            <DataTable caption="Inventory batches">
              <thead>
                <tr>
                  <th scope="col" className={thClass}>
                    Batch
                  </th>
                  <th scope="col" className={thClass}>
                    Facility
                  </th>
                  <th scope="col" className={thClass}>
                    Medicine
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
                    Available
                  </th>
                  <th scope="col" className={thClass}>
                    Status
                  </th>
                  <th scope="col" className={thClass}>
                    Usability
                  </th>
                </tr>
              </thead>
              <tbody>
                {query.data.items.map((batch) => (
                  <tr key={batch.id} className="hover:bg-surface-muted/50">
                    <th scope="row" className={`${tdClass} whitespace-nowrap text-left`}>
                      <Link to={`/inventory/batches/${batch.id}`} className={linkClass}>
                        {batch.batch_number}
                      </Link>
                    </th>
                    <td className={tdClass}>{batch.facility.name}</td>
                    <td className={tdClass}>
                      {batch.medicine.name}
                      <span className="block text-xs text-ink-muted">
                        {batch.medicine.strength} · {batch.medicine.base_unit}
                      </span>
                    </td>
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
                    </td>
                    <td className={`${tdClass} whitespace-nowrap`}>
                      {batch.is_expired ? 'Expired' : batch.is_usable ? 'Usable' : 'Not usable'}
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
