import { useState } from 'react';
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
import { SlideOverDrawer } from '../../components/common/SlideOverDrawer';
import { WidgetHeader } from '../../components/common/WidgetPanel';
import { useBatch, useBatches, useFacilities, useMedicines } from '../../lib/api/inventory';
import { formatDate, formatQuantity } from '../../lib/format';
import {
  parseBoundedIntegerParam,
  parseEnumParam,
  parseOptionalBoundedIntegerParam,
  parseOptionalEnumParam,
} from '../../lib/url-params';
import { describeExpiry, SORT_OPTIONS } from './expiry';
import { BATCH_STATUSES, type BatchRow } from '../../types/api';

const PAGE_SIZE = 25;

const EXPIRY_WINDOWS = [7, 30, 60, 90];

const NOT_RECORDED = 'Not recorded';

function DetailList({ items }: { items: [string, string][] }) {
  return (
    <dl className="space-y-1.5">
      {items.map(([label, value]) => (
        <div key={label} className="flex items-baseline justify-between gap-3 text-sm">
          <dt className="min-w-0 text-ink-muted">{label}</dt>
          <dd className="tabular min-w-0 break-words text-right font-medium">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function BatchDrawerBody({ batchId }: { batchId: string }) {
  const query = useBatch(batchId);
  if (query.isPending) return <LoadingState label="Loading batch details…" />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  const b = query.data;
  const unit = b.medicine.base_unit;
  const qty = (n: number) => `${formatQuantity(n)} ${unit}`;
  const sections: { title: string; items: [string, string][] }[] = [
    {
      title: 'Medicine',
      items: [
        ['Name', b.medicine.name],
        ['Code', b.medicine.code],
        ['Strength', b.medicine.strength || NOT_RECORDED],
        ['Formulation', b.medicine.dosage_form ? labelize(b.medicine.dosage_form) : NOT_RECORDED],
        ['Route', b.medicine.route ? labelize(b.medicine.route) : NOT_RECORDED],
        [
          'Storage requirement',
          b.medicine.storage_requirement ? labelize(b.medicine.storage_requirement) : NOT_RECORDED,
        ],
      ],
    },
    {
      title: 'Batch',
      items: [
        ['Batch number', b.batch_number],
        ['Status', labelize(b.status)],
        ['Usable', b.is_expired ? 'No (expired)' : b.is_usable ? 'Yes' : 'No'],
        [
          'FEFO position',
          b.fefo_position === null ? 'Not in usable FEFO sequence' : `Position ${b.fefo_position}`,
        ],
        ['Storage condition', b.storage_condition_status ?? NOT_RECORDED],
        ['Source reference', b.source_reference ?? NOT_RECORDED],
        ['Facility', `${b.facility.name} (${b.facility.code})`],
      ],
    },
    {
      title: 'Dates',
      items: [
        ['Manufactured', b.manufactured_on ? formatDate(b.manufactured_on) : NOT_RECORDED],
        ['Expires', formatDate(b.expires_on)],
        ['Expiry', describeExpiry(b.days_to_expiry)],
      ],
    },
    {
      title: 'Quantities',
      items: [
        ['On hand', qty(b.on_hand_quantity)],
        ['Reserved', qty(b.reserved_quantity)],
        ['Free / available', qty(b.available_quantity)],
      ],
    },
  ];
  return (
    <div className="space-y-5">
      {sections.map((section) => (
        <section key={section.title} aria-label={section.title}>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-muted">
            {section.title}
          </h3>
          <DetailList items={section.items} />
        </section>
      ))}
      <section aria-label="Recent movements">
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-muted">
          Recent movements
        </h3>
        {b.movements.length === 0 ? (
          <p className="text-sm text-ink-muted">No movements recorded.</p>
        ) : (
          <ul className="space-y-1 text-sm">
            {b.movements.slice(0, 5).map((m) => (
              <li key={m.id} className="flex justify-between gap-3">
                <span className="min-w-0">
                  {labelize(m.movement_type)} · {formatDate(m.business_date)}
                </span>
                <span className="tabular">
                  {m.quantity_delta > 0 ? '+' : ''}
                  {formatQuantity(m.quantity_delta)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
      <p className="text-xs text-ink-muted">
        Position follows current expiry order among usable batches for this facility and medicine.
        Reservations on this batch: {b.reservations.length}.
      </p>
    </div>
  );
}

const detailsButton =
  'whitespace-nowrap rounded-md border border-line bg-surface px-2.5 py-1 text-sm font-medium text-ink hover:bg-surface-muted';

export function InventoryPage() {
  const [params, setParams] = useSearchParams();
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
          <button
            type="button"
            disabled={!(facilityId || medicineId || status || expiring || search)}
            onClick={() =>
              update({
                facility_id: '',
                medicine_id: '',
                status: '',
                expiring_within_days: '',
                search: '',
              })
            }
            className={`${detailsButton} disabled:cursor-not-allowed disabled:opacity-50`}
          >
            Reset filters
          </button>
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
                {query.data.items.map((batch) => (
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
                        {batch.is_expired ? 'Expired' : batch.is_usable ? 'Usable' : 'Not usable'}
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
              page={query.data.page}
              pageSize={query.data.page_size}
              total={query.data.total}
              onPageChange={(next) => update({ page: next > 1 ? String(next) : '' })}
            />
          </>
        )}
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
