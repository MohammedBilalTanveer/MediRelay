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
} from '../../components/common/DataTable';
import { PageHeader } from '../../components/common/PageHeader';
import { Pagination } from '../../components/common/Pagination';
import { EmptyState, QueryContent, UpdatingIndicator } from '../../components/common/QueryState';
import { StatusBadge, type StatusTone } from '../../components/common/StatusBadge';
import { labelize, medicineLabel } from '../../components/common/labels';
import { SlideOverDrawer } from '../../components/common/SlideOverDrawer';
import { WidgetHeader } from '../../components/common/WidgetPanel';
import { useProcurementRecommendations } from '../../lib/api/decisions';
import { useFacilities, useMedicines } from '../../lib/api/inventory';
import { formatDate, formatQuantity } from '../../lib/format';
import { parseBoundedIntegerParam, parseOptionalEnumParam } from '../../lib/url-params';
import {
  PROCUREMENT_RECOMMENDATION_STATUSES,
  type ProcurementRecommendation,
} from '../../types/api';
import { CreateProposalControl } from './CreateProposalControl';
import { primaryButton, secondaryButton } from './procurementStyles';
import { Breakdown } from './RecommendationBreakdown';

const PAGE_SIZE = 25;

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

export function ProcurementPage() {
  const [params, setParams] = useSearchParams();
  const facilityId = params.get('facility_id') ?? '';
  const medicineId = params.get('medicine_id') ?? '';
  const status = parseOptionalEnumParam(
    params.get('recommendation_status'),
    PROCUREMENT_RECOMMENDATION_STATUSES,
  );
  const supplier = params.get('supplier') ?? '';
  const region = params.get('region') ?? '';
  const search = params.get('search') ?? '';
  const [selected, setSelected] = useState<ProcurementRecommendation | null>(null);
  const page = parseBoundedIntegerParam(params.get('page'), 1, Number.MAX_SAFE_INTEGER, 1);

  function update(changes: Record<string, string>) {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    if (!('page' in changes)) next.delete('page');
    setParams(next, { replace: true });
  }

  const facilities = useFacilities({ page_size: 100 });
  const medicines = useMedicines({ page_size: 100 });
  const regions = [
    ...new Set(facilities.data?.items.map((facility) => facility.region) ?? []),
  ].sort((a, b) => a.localeCompare(b));
  const query = useProcurementRecommendations({
    facility_id: facilityId,
    medicine_id: medicineId,
    recommendation_status: status,
    supplier,
    region,
    search,
    page,
    page_size: PAGE_SIZE,
  });

  const filtersActive = Boolean(facilityId || medicineId || status || supplier || region || search);
  const fieldWrap = 'flex min-w-0 flex-col gap-1 text-sm font-medium';

  return (
    <div className="min-w-0">
      <PageHeader
        title="Procurement"
        actions={
          <Link to="/procurement/proposals" className={linkClass}>
            View procurement proposals
          </Link>
        }
        description="Review medicine order requirements after considering stock, inbound supply and supplier lead times."
      />
      <Card label="Procurement recommendations">
        <div className="border-b border-line px-4 py-3">
          <WidgetHeader
            title="Order recommendations"
            description={
              query.data
                ? `Calculated by the API as of ${formatDate(query.data.meta.as_of)}. Orders are simulated proposals only.`
                : 'Calculated by the API. Orders are simulated proposals only.'
            }
          />
        </div>
        <form
          role="search"
          aria-label="Filter recommendations"
          onSubmit={(event) => event.preventDefault()}
          className="grid grid-cols-[repeat(auto-fit,minmax(11rem,1fr))] items-end gap-3 border-b border-line bg-surface-subtle p-4"
        >
          <label className={fieldWrap}>
            Facility
            <select
              value={facilityId}
              onChange={(event) => update({ facility_id: event.target.value })}
              className={fieldClass}
            >
              <option value="">All facilities</option>
              {facilities.data?.items.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name}
                </option>
              ))}
            </select>
          </label>
          <label className={fieldWrap}>
            Medicine
            <select
              value={medicineId}
              onChange={(event) => update({ medicine_id: event.target.value })}
              className={fieldClass}
            >
              <option value="">All medicines</option>
              {medicines.data?.items.map((m) => (
                <option key={m.id} value={m.id}>
                  {medicineLabel(m)}
                </option>
              ))}
            </select>
          </label>
          <label className={fieldWrap}>
            Recommendation status
            <select
              value={status}
              onChange={(event) => update({ recommendation_status: event.target.value })}
              className={fieldClass}
            >
              <option value="">Any status</option>
              {PROCUREMENT_RECOMMENDATION_STATUSES.map((value) => (
                <option key={value} value={value}>
                  {labelize(value)}
                </option>
              ))}
            </select>
          </label>
          <label className={fieldWrap}>
            Supplier
            <input
              type="search"
              value={supplier}
              onChange={(event) => update({ supplier: event.target.value })}
              placeholder="Name or code"
              className={fieldClass}
            />
          </label>
          <label className={fieldWrap}>
            Region
            <select
              value={region}
              onChange={(event) => update({ region: event.target.value })}
              className={fieldClass}
            >
              <option value="">All regions</option>
              {regions.map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>
          </label>
          <label className={fieldWrap}>
            Search recommendations
            <input
              type="search"
              value={search}
              onChange={(event) => update({ search: event.target.value })}
              placeholder="Facility, medicine or supplier"
              className={fieldClass}
            />
          </label>
          <div className="flex items-center gap-3">
            <button
              type="button"
              disabled={!filtersActive}
              onClick={() =>
                update({
                  facility_id: '',
                  medicine_id: '',
                  recommendation_status: '',
                  supplier: '',
                  region: '',
                  search: '',
                })
              }
              className={secondaryButton}
            >
              Reset filters
            </button>
            <UpdatingIndicator active={query.isFetching && !query.isPending} />
          </div>
        </form>

        <QueryContent
          query={query}
          loadingLabel="Loading recommendations…"
          insetError
          isEmpty={(data) => data.items.length === 0}
          empty={
            <EmptyState
              title="No recommendations match these filters."
              hint="Clear a filter to see more."
            />
          }
        >
          {(data) => (
            <>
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
                  {data.items.map((row) => {
                    const key = `${row.facility.id}:${row.medicine.id}`;
                    const note = packNote(row);
                    const unit = row.medicine.base_unit;
                    return (
                      <tr key={key}>
                        <td className={`${tdClass} min-w-48`}>
                          <div className="font-medium">{row.facility.name}</div>
                          <div className="text-xs text-ink-muted">
                            {medicineLabel(row.medicine)}
                          </div>
                        </td>
                        <td className={`${tdClass} min-w-28`}>
                          {row.supplier?.name ?? 'None recommended'}
                        </td>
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
                            {row.estimated_arrival_date
                              ? formatDate(row.estimated_arrival_date)
                              : 'Not available'}
                          </div>
                        </td>
                        <td className={tdClass}>{riskCell(row)}</td>
                        <td className={`${tdClass} bg-surface md:sticky ${stickyActionEdge}`}>
                          <div className="flex flex-nowrap items-center gap-2">
                            <button
                              type="button"
                              className={secondaryButton}
                              onClick={() => setSelected(row)}
                            >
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
                  })}
                </tbody>
              </DataTable>
              <Pagination
                page={data.page}
                pageSize={data.page_size}
                total={data.total}
                onPageChange={(next) => update({ page: String(next) })}
              />
            </>
          )}
        </QueryContent>
      </Card>
      {selected ? (
        <SlideOverDrawer
          side="right"
          title="Order breakdown"
          description={`${selected.facility.name} · ${medicineLabel(selected.medicine)}`}
          onClose={() => setSelected(null)}
        >
          <Breakdown row={selected} />
        </SlideOverDrawer>
      ) : null}
    </div>
  );
}
