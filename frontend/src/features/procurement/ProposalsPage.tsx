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
import { ApprovalsTabs } from '../transfers/ApprovalsTabs';
import { PageHeader } from '../../components/common/PageHeader';
import { Pagination } from '../../components/common/Pagination';
import { EmptyState, QueryContent, UpdatingIndicator } from '../../components/common/QueryState';
import { labelize, medicineLabel } from '../../components/common/labels';
import { ProcurementStatusBadge } from '../../components/common/workflowUi';
import { useFacilities } from '../../lib/api/inventory';
import { useProposals } from '../../lib/api/workflow';
import { formatQuantity } from '../../lib/format';
import { parseBoundedIntegerParam, parseOptionalEnumParam } from '../../lib/url-params';
import { PROCUREMENT_STATUSES } from '../../types/api';
import { formatDateTime } from '../../lib/workflow';

const PAGE_SIZE = 25;

export function ProposalsPage() {
  const [params, setParams] = useSearchParams();
  const status = parseOptionalEnumParam(params.get('status'), PROCUREMENT_STATUSES);
  const facilityId = params.get('facility_id') ?? '';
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
  const query = useProposals({
    status,
    facility_id: facilityId,
    page,
    page_size: PAGE_SIZE,
  });

  return (
    <div>
      <PageHeader
        title="Approvals"
        description="Review simulated transfer and procurement proposals before updating the demo supply network. No real purchase occurs."
      />
      <ApprovalsTabs />
      <p className="mb-3 text-sm">
        <Link to="/procurement" className={linkClass}>
          Back to procurement recommendations
        </Link>
      </p>
      <Card label="Procurement proposals">
        <form
          role="search"
          aria-label="Filter proposals"
          onSubmit={(event) => event.preventDefault()}
          className="flex flex-wrap items-end gap-3 border-b border-line bg-surface-subtle p-4"
        >
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Status
            <select
              value={status}
              onChange={(event) => update({ status: event.target.value })}
              className={fieldClass}
            >
              <option value="">Any status</option>
              {PROCUREMENT_STATUSES.map((value) => (
                <option key={value} value={value}>
                  {labelize(value)}
                </option>
              ))}
            </select>
          </label>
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
          <UpdatingIndicator active={query.isFetching && !query.isPending} />
        </form>

        <QueryContent
          query={query}
          loadingLabel="Loading proposals…"
          insetError
          isEmpty={(data) => data.items.length === 0}
          empty={
            <EmptyState
              title="No proposals match these filters."
              hint="Clear a filter to see more."
            />
          }
        >
          {(data) => (
            <>
              <DataTable caption="Procurement proposals">
                <thead>
                  <tr>
                    <th scope="col" className={thClass}>
                      Proposal
                    </th>
                    <th scope="col" className={thClass}>
                      Facility
                    </th>
                    <th scope="col" className={thClass}>
                      Medicine
                    </th>
                    <th scope="col" className={thNumClass}>
                      Quantity
                    </th>
                    <th scope="col" className={thClass}>
                      Supplier
                    </th>
                    <th scope="col" className={thClass}>
                      Status
                    </th>
                    <th scope="col" className={thClass}>
                      Created
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((p) => (
                    <tr key={p.id}>
                      <td className={`${tdClass} whitespace-nowrap`}>
                        <Link
                          to={`/procurement/proposals/${encodeURIComponent(p.id)}`}
                          className={linkClass}
                        >
                          {p.proposal_code}
                        </Link>
                      </td>
                      <td className={tdClass}>{p.facility.name}</td>
                      <td className={tdClass}>{medicineLabel(p.medicine)}</td>
                      <td className={tdNumClass}>
                        {formatQuantity(p.requested_quantity)} {p.medicine.base_unit}
                      </td>
                      <td className={tdClass}>{p.supplier?.name ?? '—'}</td>
                      <td className={tdClass}>
                        <ProcurementStatusBadge status={p.status} />
                      </td>
                      <td className={tdClass}>{formatDateTime(p.created_at)}</td>
                    </tr>
                  ))}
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
    </div>
  );
}
