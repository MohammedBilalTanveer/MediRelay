import { ErrorState, LoadingState } from '../../components/common/QueryState';
import { labelize } from '../../components/common/labels';
import { useBatch } from '../../lib/api/inventory';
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

export function BatchDrawerBody({ batchId }: { batchId: string }) {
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
