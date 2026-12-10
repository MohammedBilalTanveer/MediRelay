import { formatDate, formatQuantity } from '../../lib/format';
import type { ProcurementRecommendation } from '../../types/api';
import { ReasonList } from '../redistribution/candidateParts';

const NA = 'Not available';

function arrivalVsStockout(row: ProcurementRecommendation): string {
  if (!row.estimated_arrival_date || !row.projected_stockout_date) return NA;
  return row.stockout_before_supplier_arrival
    ? 'Arrives after the projected stockout'
    : 'Arrives before the projected stockout';
}

/** Arithmetic and assumptions exactly as returned by the API (no client-side calculation). */
export function Breakdown({ row }: { row: ProcurementRecommendation }) {
  const unit = row.medicine.base_unit;
  const withUnit = (value: number | null) =>
    value === null ? NA : `${formatQuantity(value)} ${unit}`;
  const sections: { title: string; items: [string, string][] }[] = [
    {
      title: 'Demand and targets',
      items: [
        ['Adjusted ADC', row.adjusted_adc === null ? NA : row.adjusted_adc.toFixed(2)],
        ['Forecast demand', withUnit(row.forecast_demand)],
        ['Safety stock', withUnit(row.safety_stock)],
        ['Target stock', withUnit(row.target_stock)],
        ['Review period', `${row.review_period_days} days`],
        ['Planning horizon', `${row.planning_horizon_days} days`],
      ],
    },
    {
      title: 'Supply already counted',
      items: [
        ['Usable available', withUnit(row.usable_available_quantity)],
        ['Qualifying inbound', withUnit(row.qualifying_inbound_quantity)],
        ['Projected expiry loss', withUnit(row.projected_expiry_loss)],
        ['Conditional inbound (not counted)', withUnit(row.conditional_inbound_quantity)],
      ],
    },
    {
      title: 'Requirement and order',
      items: [
        ['Raw net requirement', withUnit(row.net_requirement)],
        ['Net if conditional received', withUnit(row.net_requirement_if_conditional_received)],
        ['Pack size', row.pack_size === null ? NA : formatQuantity(row.pack_size)],
        [
          'Minimum order quantity',
          row.minimum_order_quantity === null ? NA : formatQuantity(row.minimum_order_quantity),
        ],
        ['Suggested order (rounded)', withUnit(row.suggested_order_quantity)],
      ],
    },
    {
      title: 'Timing',
      items: [
        ['Supplier', row.supplier?.name ?? NA],
        [
          'Lead time',
          row.lead_time_known && row.lead_time_days !== null ? `${row.lead_time_days} days` : NA,
        ],
        [
          'Expected arrival',
          row.estimated_arrival_date ? formatDate(row.estimated_arrival_date) : NA,
        ],
        [
          'Projected stockout',
          row.projected_stockout_date ? formatDate(row.projected_stockout_date) : NA,
        ],
        ['Arrival vs stockout', arrivalVsStockout(row)],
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
          <dl className="space-y-1.5">
            {section.items.map(([label, value]) => (
              <div key={label} className="flex items-baseline justify-between gap-3 text-sm">
                <dt className="min-w-0 text-ink-muted">{label}</dt>
                <dd className="tabular min-w-0 text-right font-medium">{value}</dd>
              </div>
            ))}
          </dl>
        </section>
      ))}
      <ReasonList codes={row.reason_codes} warnings={row.warnings} />
      <p className="text-xs text-ink-muted">
        All figures are calculated by the API from synthetic demo data. Pending transfers are not
        counted as supply.
      </p>
    </div>
  );
}
