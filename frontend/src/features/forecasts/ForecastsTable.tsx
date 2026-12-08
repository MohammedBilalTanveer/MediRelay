import { Link } from 'react-router';

import {
  DataTable,
  linkClass,
  tdClass,
  tdNumClass,
  thClass,
  thNumClass,
} from '../../components/common/DataTable';
import { DataQualityBadge, RiskBadge } from '../../components/common/RiskBadge';
import { medicineLabel } from '../../components/common/labels';
import { reasonText } from '../../components/common/reasonCodes';
import { formatDate, formatQuantity } from '../../lib/format';
import type { StockoutRiskRow } from '../../types/api';

function forecastPath(row: StockoutRiskRow): string {
  return `/forecasts/${encodeURIComponent(row.facility.id)}/${encodeURIComponent(row.medicine.id)}`;
}

/** Unknown (not computable) is shown distinctly from a computed zero. */
function daysCover(row: StockoutRiskRow): string {
  if (row.days_of_cover === null) return 'Unknown';
  return row.days_of_cover.toFixed(1);
}

function stockoutDate(row: StockoutRiskRow): string {
  if (row.projected_stockout_date) return formatDate(row.projected_stockout_date);
  return row.days_of_cover === null ? 'Unknown' : 'None projected';
}

function leadTime(row: StockoutRiskRow): string {
  return row.lead_time_known && row.lead_time_days !== null
    ? `${row.lead_time_days} days`
    : 'Unknown';
}

/** Rows are rendered in API order; nothing is re-sorted or recomputed here. */
export function ForecastsTable({ rows, caption }: { rows: StockoutRiskRow[]; caption: string }) {
  return (
    <DataTable caption={caption}>
      <thead>
        <tr>
          <th scope="col" className={thClass}>
            Facility / Medicine
          </th>
          <th scope="col" className={thNumClass}>
            Usable available
          </th>
          <th scope="col" className={thNumClass}>
            Days cover
          </th>
          <th scope="col" className={thClass}>
            Projected stockout
          </th>
          <th scope="col" className={thClass}>
            Supplier lead time
          </th>
          <th scope="col" className={thClass}>
            Data quality
          </th>
          <th scope="col" className={thClass}>
            Risk
          </th>
          <th scope="col" className={thClass}>
            Reasons
          </th>
          <th scope="col" className={thClass}>
            Details
          </th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={`${row.facility.id}:${row.medicine.id}`}>
            <td className={`${tdClass} min-w-48`}>
              <div className="font-medium">{row.facility.name}</div>
              <div className="text-xs text-ink-muted">{medicineLabel(row.medicine)}</div>
            </td>
            <td className={tdNumClass}>
              {formatQuantity(row.usable_available_quantity)} {row.medicine.base_unit}
            </td>
            <td className={tdNumClass}>{daysCover(row)}</td>
            <td className={`${tdClass} whitespace-nowrap`}>
              {stockoutDate(row)}
              {row.days_until_stockout !== null ? (
                <span className="tabular block text-xs text-ink-muted">
                  in {row.days_until_stockout} d
                </span>
              ) : null}
            </td>
            <td className={`${tdClass} whitespace-nowrap`}>{leadTime(row)}</td>
            <td className={tdClass}>
              <DataQualityBadge status={row.data_quality_status} />
            </td>
            <td className={tdClass}>
              <RiskBadge level={row.risk_level} />
            </td>
            <td className={`${tdClass} min-w-56 text-xs leading-snug text-ink-muted`}>
              {row.reason_codes.length === 0
                ? 'No reasons recorded'
                : row.reason_codes.slice(0, 2).map(reasonText).join('; ')}
              {row.reason_codes.length > 2 ? ` (+${row.reason_codes.length - 2} more)` : ''}
            </td>
            <td className={`${tdClass} whitespace-nowrap`}>
              <Link to={forecastPath(row)} className={linkClass}>
                View details
                <span className="sr-only">
                  {' '}
                  for {row.facility.name}, {medicineLabel(row.medicine)}
                </span>
              </Link>
            </td>
          </tr>
        ))}
      </tbody>
    </DataTable>
  );
}
