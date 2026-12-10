import {
  DataTable,
  tdClass,
  tdNumClass,
  thClass,
  thNumClass,
} from '../../components/common/DataTable';
import { LoadingState } from '../../components/common/QueryState';
import { RiskBadge } from '../../components/common/RiskBadge';
import { ActionButton } from '../../components/common/workflowUi';
import { useStockoutRisks } from '../../lib/api/analytics';
import { formatQuantity } from '../../lib/format';

/** Shown before a recipient is chosen: critical pairs the API ranks first, one click to load. */
export function CriticalShortcuts({
  onPick,
}: {
  onPick: (facilityId: string, medicineId: string) => void;
}) {
  const risks = useStockoutRisks({ risk_level: 'critical', page_size: 12 });
  if (risks.isPending) return <LoadingState label="Loading critical shortages…" variant="panel" />;
  if (risks.isError || risks.data.items.length === 0) return null;
  return (
    <section aria-labelledby="critical-shortcuts" className="border-t border-line">
      <h2 id="critical-shortcuts" className="px-4 pt-4 text-[0.9375rem] font-semibold text-ink">
        Critical shortages needing a donor
      </h2>
      <p className="px-4 pt-0.5 text-[0.8125rem] text-ink-muted">
        Ranked by the stockout forecast. Choose one to load its donor options.
      </p>
      <div className="pt-3 sm:p-4 sm:pt-3">
        <DataTable caption="Critical facility–medicine pairs">
          <thead>
            <tr>
              <th scope="col" className={thClass}>
                Facility / medicine
              </th>
              <th scope="col" className={`${thNumClass} hidden sm:table-cell`}>
                Usable stock
              </th>
              <th scope="col" className={thNumClass}>
                Days left
              </th>
              <th scope="col" className={`${thClass} hidden sm:table-cell`}>
                Risk
              </th>
              <th scope="col" className={thClass}>
                <span className="sr-only">Action</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {risks.data.items.map((row) => (
              <tr key={`${row.facility.id}:${row.medicine.id}`}>
                <td className={`${tdClass} min-w-32`}>
                  <span className="block font-medium">{row.facility.name}</span>
                  <span className="block text-xs text-ink-muted">{row.medicine.name}</span>
                </td>
                <td className={`${tdNumClass} hidden sm:table-cell`}>
                  {formatQuantity(row.usable_available_quantity)} {row.medicine.base_unit}
                </td>
                <td className={tdNumClass}>{row.days_until_stockout ?? '—'}</td>
                <td className={`${tdClass} hidden sm:table-cell`}>
                  <RiskBadge level={row.risk_level} />
                </td>
                <td className={`${tdClass} text-right`}>
                  <ActionButton onClick={() => onPick(row.facility.id, row.medicine.id)}>
                    <span className="whitespace-nowrap">Find donors</span>
                    <span className="sr-only">
                      {' '}
                      for {row.medicine.name} at {row.facility.name}
                    </span>
                  </ActionButton>
                </td>
              </tr>
            ))}
          </tbody>
        </DataTable>
      </div>
    </section>
  );
}
