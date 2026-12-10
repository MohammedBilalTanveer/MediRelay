import { DataTable, tdClass, tdNumClass, thClass } from '../../components/common/DataTable';
import { StatusBadge, type StatusTone } from '../../components/common/StatusBadge';
import { labelize, medicineLabel } from '../../components/common/labels';
import { formatDate, formatQuantity } from '../../lib/format';
import {
  PROCUREMENT_RECOMMENDATION_STATUSES,
  type ProcurementRecommendation,
} from '../../types/api';
import { CreateProposalControl } from './CreateProposalControl';
import { primaryButton, secondaryButton } from './procurementStyles';

const STATUS_TONE: Record<(typeof PROCUREMENT_RECOMMENDATION_STATUSES)[number], StatusTone> = {
  order_recommended: 'warning',
  no_order_needed: 'success',
  not_computable: 'neutral',
};

function packNote(row: ProcurementRecommendation): string {
  const parts: string[] = [];
  if (row.pack_size !== null) parts.push(`pack ${formatQuantity(row.pack_size)}`);
  if (row.minimum_order_quantity !== null)
    parts.push(`MOQ ${formatQuantity(row.minimum_order_quantity)}`);
  return parts.join(' · ');
}

/** Two-line headers for short numeric columns keep the table within a 1366 px desktop. */
const thWrapClass = thClass.replace('whitespace-nowrap', 'whitespace-normal');
const thWrapNumClass = `${thWrapClass} text-right`;

/** Actions stay reachable when a narrow viewport scrolls the table inside its container. */
const stickyActionEdge = 'md:right-0 md:shadow-[-6px_0_8px_-6px_rgb(15_23_42/0.18)]';

function riskCell(row: ProcurementRecommendation) {
  return (
    <div className="space-y-1">
      <StatusBadge
        tone={STATUS_TONE[row.recommendation_status]}
        label={labelize(row.recommendation_status)}
      />
      <div className="text-xs text-ink-muted">
        Stockout:{' '}
        {row.projected_stockout_date ? formatDate(row.projected_stockout_date) : 'None projected'}
      </div>
      {row.stockout_before_supplier_arrival ? (
        <StatusBadge tone="critical" label="Arrives after stockout" />
      ) : null}
    </div>
  );
}

function RecommendationRow({
  row,
  onBreakdown,
}: {
  row: ProcurementRecommendation;
  onBreakdown: (row: ProcurementRecommendation) => void;
}) {
  const note = packNote(row);
  const unit = row.medicine.base_unit;
  return (
    <tr>
      <td className={`${tdClass} min-w-48`}>
        <div className="font-medium">{row.facility.name}</div>
        <div className="text-xs text-ink-muted">{medicineLabel(row.medicine)}</div>
      </td>
      <td className={`${tdClass} min-w-28`}>{row.supplier?.name ?? 'None recommended'}</td>
      <td className={`${tdNumClass} whitespace-nowrap`}>
        {row.net_requirement === null
          ? 'Not available'
          : `${formatQuantity(row.net_requirement)} ${unit}`}
      </td>
      <td className={`${tdNumClass} whitespace-nowrap`}>
        {row.suggested_order_quantity === null
          ? '—'
          : `${formatQuantity(row.suggested_order_quantity)} ${unit}`}
        {note ? <div className="text-xs text-ink-muted">{note}</div> : null}
      </td>
      <td className={`${tdClass} whitespace-nowrap`}>
        <div>
          {row.lead_time_known && row.lead_time_days !== null
            ? `${row.lead_time_days} days`
            : 'Unknown'}
        </div>
        <div className="text-xs text-ink-muted">
          {row.estimated_arrival_date ? formatDate(row.estimated_arrival_date) : 'Not available'}
        </div>
      </td>
      <td className={tdClass}>{riskCell(row)}</td>
      <td className={`${tdClass} bg-surface md:sticky ${stickyActionEdge}`}>
        <div className="flex flex-nowrap items-center gap-2">
          <button type="button" className={secondaryButton} onClick={() => onBreakdown(row)}>
            Breakdown{' '}
            <span className="sr-only">
              {' '}
              for {row.facility.name}, {row.medicine.name}
            </span>
          </button>
          {row.recommendation_status === 'order_recommended' ? (
            <CreateProposalControl row={row} />
          ) : (
            <button
              type="button"
              disabled
              title="No order is recommended for this row"
              className={primaryButton}
            >
              Create proposal{' '}
              <span className="sr-only">
                {' '}
                for {row.facility.name}, {row.medicine.name} (not available)
              </span>
            </button>
          )}
        </div>
      </td>
    </tr>
  );
}

export function RecommendationTable({
  items,
  onBreakdown,
}: {
  items: readonly ProcurementRecommendation[];
  onBreakdown: (row: ProcurementRecommendation) => void;
}) {
  return (
    <DataTable caption="Procurement recommendations">
      <thead>
        <tr>
          <th scope="col" className={thClass}>
            Facility / Medicine
          </th>
          <th scope="col" className={thClass}>
            Supplier
          </th>
          <th scope="col" className={thWrapNumClass}>
            Raw requirement
          </th>
          <th scope="col" className={thWrapNumClass}>
            Suggested order
          </th>
          <th scope="col" className={thWrapClass}>
            Lead time / arrival
          </th>
          <th scope="col" className={thWrapClass}>
            Stockout / arrival risk
          </th>
          <th scope="col" className={`${thClass} z-20 ${stickyActionEdge}`}>
            Actions
          </th>
        </tr>
      </thead>
      <tbody>
        {items.map((row) => (
          <RecommendationRow
            key={`${row.facility.id}:${row.medicine.id}`}
            row={row}
            onBreakdown={onBreakdown}
          />
        ))}
      </tbody>
    </DataTable>
  );
}
