import { Fragment, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router';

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
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { PageHeader } from '../../components/common/PageHeader';
import { Pagination } from '../../components/common/Pagination';
import {
  EmptyState,
  ErrorState,
  LoadingState,
  UpdatingIndicator,
} from '../../components/common/QueryState';
import { StatusBadge, type StatusTone } from '../../components/common/StatusBadge';
import { labelize, medicineLabel } from '../../components/common/labels';
import { ActionButton } from '../../components/common/workflowUi';
import { useDemoActions } from '../../lib/workflow';
import { useProcurementRecommendations } from '../../lib/api/decisions';
import { useFacilities, useMedicines } from '../../lib/api/inventory';
import { useCreateProposal } from '../../lib/api/workflow';
import { formatDate, formatQuantity } from '../../lib/format';
import {
  PROCUREMENT_RECOMMENDATION_STATUSES,
  type ProcurementRecommendation,
  type ProcurementRecommendationStatus,
} from '../../types/api';
import { ReasonList } from '../redistribution/RedistributionPage';

const PAGE_SIZE = 25;

const STATUS_TONE: Record<ProcurementRecommendationStatus, StatusTone> = {
  order_recommended: 'warning',
  no_order_needed: 'success',
  not_computable: 'neutral',
};

const dash = (value: number | null) => (value === null ? '—' : formatQuantity(value));

function packNote(row: ProcurementRecommendation): string {
  const parts: string[] = [];
  if (row.pack_size !== null) parts.push(`pack ${formatQuantity(row.pack_size)}`);
  if (row.minimum_order_quantity !== null)
    parts.push(`MOQ ${formatQuantity(row.minimum_order_quantity)}`);
  return parts.join(' · ');
}

function Trail({ row }: { row: ProcurementRecommendation }) {
  const items: [string, string][] = [
    ['Adjusted ADC', row.adjusted_adc === null ? '—' : row.adjusted_adc.toFixed(2)],
    ['Forecast demand', dash(row.forecast_demand)],
    ['Safety stock', dash(row.safety_stock)],
    ['Target stock', dash(row.target_stock)],
    ['Usable available', formatQuantity(row.usable_available_quantity)],
    ['Qualifying inbound', formatQuantity(row.qualifying_inbound_quantity)],
    ['Projected expiry loss', dash(row.projected_expiry_loss)],
    ['Net requirement', dash(row.net_requirement)],
    ['Conditional inbound', formatQuantity(row.conditional_inbound_quantity)],
    ['Net if conditional received', dash(row.net_requirement_if_conditional_received)],
    [
      'Lead time',
      row.lead_time_known && row.lead_time_days !== null ? `${row.lead_time_days} days` : 'Unknown',
    ],
    ['Review period', `${row.review_period_days} days`],
    ['Planning horizon', `${row.planning_horizon_days} days`],
  ];
  return (
    <div className="space-y-3">
      <dl className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {items.map(([label, value]) => (
          <div key={label}>
            <dt className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
              {label}
            </dt>
            <dd className="tabular mt-0.5 text-sm">{value}</dd>
          </div>
        ))}
      </dl>
      <ReasonList codes={row.reason_codes} warnings={row.warnings} />
    </div>
  );
}

function CreateProposalControl({ row }: { row: ProcurementRecommendation }) {
  const [open, setOpen] = useState(false);
  const [quantity, setQuantity] = useState(String(row.suggested_order_quantity ?? ''));
  const navigate = useNavigate();
  const demo = useDemoActions();
  const mutation = useCreateProposal();
  const parsed = Number(quantity);
  const valid = Number.isInteger(parsed) && parsed >= 1;
  return (
    <>
      <ActionButton
        variant="primary"
        disabledReason={demo.reason}
        onClick={() => {
          setQuantity(String(row.suggested_order_quantity ?? ''));
          setOpen(true);
        }}
      >
        Create procurement proposal
        <span className="sr-only">
          {' '}
          for {row.facility.name}, {row.medicine.name}
        </span>
      </ActionButton>
      <ConfirmDialog
        open={open}
        title="Create procurement proposal"
        description={`Propose an order of ${medicineLabel(row.medicine)} for ${row.facility.name}. The API stores the recommendation as evidence.`}
        confirmLabel="Create proposal (simulated)"
        reason="optional"
        reasonLabel="Justification"
        extraValid={valid}
        pending={mutation.isPending}
        error={mutation.error}
        onClose={() => {
          setOpen(false);
          mutation.reset();
        }}
        onConfirm={(justification) =>
          mutation.mutate(
            {
              facility_id: row.facility.id,
              medicine_id: row.medicine.id,
              quantity: parsed,
              ...(row.supplier ? { supplier_id: row.supplier.id } : {}),
              ...(justification ? { justification } : {}),
            },
            {
              onSuccess: (created) => {
                setOpen(false);
                void navigate(`/procurement/proposals/${encodeURIComponent(created.id)}`);
              },
            },
          )
        }
      >
        <div className="space-y-3">
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Quantity ({row.medicine.base_unit})
            <input
              type="number"
              min={1}
              step={1}
              value={quantity}
              onChange={(e) => setQuantity(e.target.value)}
              className={fieldClass}
            />
          </label>
          <p className="text-sm">Supplier: {row.supplier?.name ?? 'None recommended'}</p>
        </div>
      </ConfirmDialog>
    </>
  );
}

export function ProcurementPage() {
  const [params, setParams] = useSearchParams();
  const facilityId = params.get('facility_id') ?? '';
  const medicineId = params.get('medicine_id') ?? '';
  const status = params.get('recommendation_status') ?? '';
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

  const facilities = useFacilities({ page_size: 100 });
  const medicines = useMedicines({ page_size: 100 });
  const query = useProcurementRecommendations({
    facility_id: facilityId,
    medicine_id: medicineId,
    recommendation_status: status as ProcurementRecommendationStatus | '',
    page,
    page_size: PAGE_SIZE,
  });

  return (
    <div>
      <PageHeader
        title="Procurement recommendations"
        actions={
          <Link to="/procurement/proposals" className={linkClass}>
            View procurement proposals
          </Link>
        }
        description={
          query.data
            ? `Order recommendations calculated by the API as of ${formatDate(query.data.meta.as_of)}.`
            : 'Order recommendations calculated by the API.'
        }
      />
      <Card label="Procurement recommendations">
        <form
          role="search"
          aria-label="Filter recommendations"
          onSubmit={(event) => event.preventDefault()}
          className="flex flex-wrap items-end gap-3 border-b border-line p-4"
        >
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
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
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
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
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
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
          <UpdatingIndicator active={query.isFetching && !query.isPending} />
        </form>

        {query.isPending ? (
          <LoadingState label="Loading recommendations…" />
        ) : query.isError ? (
          <div className="p-4">
            <ErrorState error={query.error} onRetry={() => void query.refetch()} />
          </div>
        ) : query.data.items.length === 0 ? (
          <EmptyState
            title="No recommendations match these filters."
            hint="Clear a filter to see more."
          />
        ) : (
          <>
            <DataTable caption="Procurement recommendations">
              <thead>
                <tr>
                  <th scope="col" className={thClass}>
                    Facility
                  </th>
                  <th scope="col" className={thClass}>
                    Medicine
                  </th>
                  <th scope="col" className={thClass}>
                    Status
                  </th>
                  <th scope="col" className={thNumClass}>
                    Suggested order
                  </th>
                  <th scope="col" className={thClass}>
                    Supplier
                  </th>
                  <th scope="col" className={thClass}>
                    ETA
                  </th>
                  <th scope="col" className={thClass}>
                    Projected stockout
                  </th>
                  <th scope="col" className={thNumClass}>
                    Net requirement
                  </th>
                  <th scope="col" className={thClass}>
                    Calculation
                  </th>
                  <th scope="col" className={thClass}>
                    Action
                  </th>
                </tr>
              </thead>
              <tbody>
                {query.data.items.map((row) => {
                  const key = `${row.facility.id}:${row.medicine.id}`;
                  const note = packNote(row);
                  return (
                    <Fragment key={key}>
                      <tr>
                        <td className={tdClass}>{row.facility.name}</td>
                        <td className={tdClass}>{medicineLabel(row.medicine)}</td>
                        <td className={tdClass}>
                          <StatusBadge
                            tone={STATUS_TONE[row.recommendation_status]}
                            label={labelize(row.recommendation_status)}
                          />
                        </td>
                        <td className={tdNumClass}>
                          {row.suggested_order_quantity === null
                            ? '—'
                            : `${formatQuantity(row.suggested_order_quantity)} ${row.medicine.base_unit}`}
                          {note ? <div className="text-xs text-ink-muted">{note}</div> : null}
                        </td>
                        <td className={tdClass}>{row.supplier?.name ?? '—'}</td>
                        <td className={tdClass}>
                          {row.estimated_arrival_date
                            ? formatDate(row.estimated_arrival_date)
                            : '—'}
                        </td>
                        <td className={tdClass}>
                          {row.projected_stockout_date
                            ? formatDate(row.projected_stockout_date)
                            : '—'}
                          {row.stockout_before_supplier_arrival ? (
                            <div className="mt-1">
                              <StatusBadge tone="critical" label="Arrives after stockout" />
                            </div>
                          ) : null}
                        </td>
                        <td className={tdNumClass}>{dash(row.net_requirement)}</td>
                        <td className={tdClass}>
                          <details>
                            <summary
                              aria-label={`Calculation trail for ${row.facility.name}, ${row.medicine.name}`}
                              className="cursor-pointer text-sm font-medium text-primary-ink"
                            >
                              Show trail
                            </summary>
                            <div className="mt-2 min-w-[28rem] rounded-md border border-line bg-surface-muted p-3">
                              <Trail row={row} />
                            </div>
                          </details>
                        </td>
                        <td className={tdClass}>
                          {row.recommendation_status === 'order_recommended' ? (
                            <CreateProposalControl row={row} />
                          ) : (
                            '—'
                          )}
                        </td>
                      </tr>
                    </Fragment>
                  );
                })}
              </tbody>
            </DataTable>
            <Pagination
              page={query.data.page}
              pageSize={query.data.page_size}
              total={query.data.total}
              onPageChange={(next) => update({ page: String(next) })}
            />
          </>
        )}
      </Card>
    </div>
  );
}
