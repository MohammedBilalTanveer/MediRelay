import { ErrorState, LoadingState } from '../../components/common/QueryState';
import { labelize } from '../../components/common/labels';
import { useBatch } from '../../lib/api/inventory';
import type { BatchDetail } from '../../types/api';
import { formatDate, formatQuantity } from '../../lib/format';
import { describeExpiry } from './expiry';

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

type Item = [string, string];

function recordedLabel(value: string | null | undefined): string {
  return value ? labelize(value) : NOT_RECORDED;
}

function usableText(b: BatchDetail): string {
  if (b.is_expired) return 'No (expired)';
  return b.is_usable ? 'Yes' : 'No';
}

function medicineItems(m: BatchDetail['medicine']): Item[] {
  return [
    ['Name', m.name],
    ['Code', m.code],
    ['Strength', m.strength || NOT_RECORDED],
    ['Formulation', recordedLabel(m.dosage_form)],
    ['Route', recordedLabel(m.route)],
    ['Storage requirement', recordedLabel(m.storage_requirement)],
  ];
}

function batchItems(b: BatchDetail): Item[] {
  return [
    ['Batch number', b.batch_number],
    ['Status', labelize(b.status)],
    ['Usable', usableText(b)],
    [
      'FEFO position',
      b.fefo_position === null ? 'Not in usable FEFO sequence' : `Position ${b.fefo_position}`,
    ],
    ['Storage condition', b.storage_condition_status ?? NOT_RECORDED],
    ['Source reference', b.source_reference ?? NOT_RECORDED],
    ['Facility', `${b.facility.name} (${b.facility.code})`],
  ];
}

function batchSections(b: BatchDetail): { title: string; items: Item[] }[] {
  const qty = (n: number) => `${formatQuantity(n)} ${b.medicine.base_unit}`;
  return [
    { title: 'Medicine', items: medicineItems(b.medicine) },
    { title: 'Batch', items: batchItems(b) },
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
}

function RecentMovements({ movements }: { movements: BatchDetail['movements'] }) {
  if (movements.length === 0) {
    return <p className="text-sm text-ink-muted">No movements recorded.</p>;
  }
  return (
    <ul className="space-y-1 text-sm">
      {movements.slice(0, 5).map((m) => (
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
  );
}

export function BatchDrawerBody({ batchId }: { batchId: string }) {
  const query = useBatch(batchId);
  if (query.isPending) return <LoadingState label="Loading batch details…" />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  const b = query.data;
  return (
    <div className="space-y-5">
      {batchSections(b).map((section) => (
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
        <RecentMovements movements={b.movements} />
      </section>
      <p className="text-xs text-ink-muted">
        Position follows current expiry order among usable batches for this facility and medicine.
        Reservations on this batch: {b.reservations.length}.
      </p>
    </div>
  );
}
