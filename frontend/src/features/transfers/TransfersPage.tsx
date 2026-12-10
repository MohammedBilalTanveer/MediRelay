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
import { ApprovalsTabs } from './ApprovalsTabs';
import { PageHeader } from '../../components/common/PageHeader';
import { Pagination } from '../../components/common/Pagination';
import { EmptyState, QueryContent, UpdatingIndicator } from '../../components/common/QueryState';
import { labelize, medicineLabel } from '../../components/common/labels';
import { TransferStatusBadge } from '../../components/common/workflowUi';
import { useFacilities } from '../../lib/api/inventory';
import { useTransfers } from '../../lib/api/workflow';
import { formatDate, formatQuantity } from '../../lib/format';
import { parseBoundedIntegerParam, parseOptionalEnumParam } from '../../lib/url-params';
import { TRANSFER_STATUSES } from '../../types/api';

const PAGE_SIZE = 25;

export function TransfersPage() {
  const [params, setParams] = useSearchParams();
  const status = parseOptionalEnumParam(params.get('status'), TRANSFER_STATUSES);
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
  const query = useTransfers({
    status,
    facility_id: facilityId,
    page,
    page_size: PAGE_SIZE,
  });

  return (
    <div>
      <PageHeader
        title="Approvals"
        description="Review simulated transfer and procurement proposals before updating the demo supply network. Approvals are demo operator actions, not real authorisations."
      />
      <ApprovalsTabs />
      <Card label="Transfer proposals">
        <form
          role="search"
          aria-label="Filter transfers"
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
              {TRANSFER_STATUSES.map((value) => (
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
          loadingLabel="Loading transfers…"
          insetError
          isEmpty={(data) => data.items.length === 0}
          empty={
            <EmptyState
              title="No transfers match these filters."
              hint="Clear a filter to see more."
            />
          }
        >
          {(data) => (
            <>
              <DataTable caption="Transfer proposals">
                <thead>
                  <tr>
                    <th scope="col" className={thClass}>
                      Proposal
                    </th>
                    <th scope="col" className={thClass}>
                      Medicine
                    </th>
                    <th scope="col" className={thClass}>
                      Donor
                    </th>
                    <th scope="col" className={thClass}>
                      Recipient
                    </th>
                    <th scope="col" className={thNumClass}>
                      Quantity
                    </th>
                    <th scope="col" className={thClass}>
                      Status
                    </th>
                    <th scope="col" className={thClass}>
                      Proposed arrival
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((t) => (
                    <tr key={t.id}>
                      <td className={`${tdClass} whitespace-nowrap`}>
                        <Link to={`/transfers/${encodeURIComponent(t.id)}`} className={linkClass}>
                          {t.proposal_code}
                        </Link>
                      </td>
                      <td className={tdClass}>{medicineLabel(t.medicine)}</td>
                      <td className={tdClass}>{t.donor.name}</td>
                      <td className={tdClass}>{t.recipient.name}</td>
                      <td className={tdNumClass}>
                        {formatQuantity(t.proposed_quantity)} {t.medicine.base_unit}
                      </td>
                      <td className={tdClass}>
                        <TransferStatusBadge status={t.status} />
                      </td>
                      <td className={tdClass}>{formatDate(t.proposed_arrival_date)}</td>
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
