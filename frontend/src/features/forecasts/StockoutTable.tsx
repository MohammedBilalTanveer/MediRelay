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
import { formatDate, formatQuantity } from '../../lib/format';
import type { StockoutRiskRow } from '../../types/api';
import { medicineLabel } from '../../components/common/labels';

function forecastPath(row: StockoutRiskRow): string {
  return `/forecasts/${encodeURIComponent(row.facility.id)}/${encodeURIComponent(row.medicine.id)}`;
}

/** Rows are rendered in API order (S6); nothing is re-sorted or recomputed here. */
export function StockoutTable({ rows, caption }: { rows: StockoutRiskRow[]; caption: string }) {
  return (
    <DataTable caption={caption}>
      <thead>
        <tr>
          <th scope="col" className={thClass}>
            Facility
          </th>
          <th scope="col" className={thClass}>
            Medicine
          </th>
          <th scope="col" className={thNumClass}>
            Usable available
          </th>
          <th scope="col" className={thNumClass}>
            Days until stockout
          </th>
          <th scope="col" className={thClass}>
            Stockout date
          </th>
          <th scope="col" className={thClass}>
            Risk
          </th>
          <th scope="col" className={thClass}>
            Data quality
          </th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={`${row.facility.id}:${row.medicine.id}`}>
            <td className={tdClass}>{row.facility.name}</td>
            <td className={tdClass}>
              <Link to={forecastPath(row)} className={linkClass}>
                {medicineLabel(row.medicine)}
              </Link>
            </td>
            <td className={tdNumClass}>
              {formatQuantity(row.usable_available_quantity)} {row.medicine.base_unit}
            </td>
            <td className={tdNumClass}>
              {row.days_until_stockout === null ? '—' : row.days_until_stockout}
            </td>
            <td className={tdClass}>
              {row.projected_stockout_date ? formatDate(row.projected_stockout_date) : '—'}
            </td>
            <td className={tdClass}>
              <RiskBadge level={row.risk_level} />
            </td>
            <td className={tdClass}>
              <DataQualityBadge status={row.data_quality_status} />
            </td>
          </tr>
        ))}
      </tbody>
    </DataTable>
  );
}
