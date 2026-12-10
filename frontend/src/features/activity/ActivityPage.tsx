import { Fragment, useState } from 'react';
import { useSearchParams } from 'react-router';

import { Card, DataTable, fieldClass, tdClass, thClass } from '../../components/common/DataTable';
import { PageHeader } from '../../components/common/PageHeader';
import { Pagination } from '../../components/common/Pagination';
import { EmptyState, QueryContent, UpdatingIndicator } from '../../components/common/QueryState';
import { WidgetHeader } from '../../components/common/WidgetPanel';
import { labelize } from '../../components/common/labels';
import { StateTable } from '../../components/common/workflowUi';
import { formatDateTime } from '../../lib/workflow';
import { useAuditLogs } from '../../lib/api/workflow';
import { parseBoundedIntegerParam, parseOptionalEnumParam } from '../../lib/url-params';
import { ACTOR_TYPES } from '../../types/api';

const PAGE_SIZE = 25;

/** Suggestions only: the contract does not enumerate entity_type values. */
const ENTITY_TYPE_HINTS = [
  'transfer_proposal',
  'procurement_proposal',
  'inventory_batch',
  'stock_reservation',
  'scenario_run',
  'demo_data',
];

const ACTIONS = [
  'TRANSFER_PROPOSED',
  'TRANSFER_APPROVED',
  'TRANSFER_REJECTED',
  'TRANSFER_CANCELLED',
  'TRANSFER_DISPATCHED_SIMULATED',
  'TRANSFER_RECEIVED_SIMULATED',
  'RESERVATION_CREATED',
  'RESERVATION_RELEASED',
  'RESERVATION_CONSUMED',
  'PROCUREMENT_PROPOSED',
  'PROCUREMENT_APPROVED',
  'PROCUREMENT_REJECTED',
  'PROCUREMENT_CANCELLED',
  'PROCUREMENT_ORDERED_SIMULATED',
  'PROCUREMENT_RECEIVED_SIMULATED',
  'BATCH_STATUS_CHANGED',
  'SCENARIO_RUN_CREATED',
  'DEMO_DATA_SEEDED',
  'DEMO_DATA_RESET',
];

export function ActivityPage() {
  const [params, setParams] = useSearchParams();
  const entityType = params.get('entity_type') ?? '';
  const action = params.get('action') ?? '';
  const actorType = parseOptionalEnumParam(params.get('actor_type'), ACTOR_TYPES);
  const from = params.get('from') ?? '';
  const to = params.get('to') ?? '';
  const page = parseBoundedIntegerParam(params.get('page'), 1, Number.MAX_SAFE_INTEGER, 1);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());

  function update(changes: Record<string, string>) {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    if (!('page' in changes)) next.delete('page');
    setParams(next, { replace: true });
  }

  function toggle(id: string) {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  const query = useAuditLogs({
    entity_type: entityType,
    action,
    actor_type: actorType,
    from,
    to,
    page,
    page_size: PAGE_SIZE,
  });

  return (
    <div className="min-w-0">
      <PageHeader
        title="Audit Trail"
        description="Read-only record of simulated approvals, stock changes and demo events, newest first."
      />
      <Card label="Audit log">
        <div className="border-b border-line px-4 py-3">
          <WidgetHeader
            title="Audit log entries"
            description="Append-only and read-only. Actor labels are static demo attributions, not verified identities."
          />
        </div>
        <form
          role="search"
          aria-label="Filter audit log"
          onSubmit={(event) => event.preventDefault()}
          className="grid grid-cols-[repeat(auto-fit,minmax(11rem,1fr))] items-end gap-3 border-b border-line bg-surface-subtle p-4"
        >
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Entity type
            <input
              type="text"
              list="audit-entity-types"
              value={entityType}
              placeholder="e.g. transfer_proposal"
              onChange={(e) => update({ entity_type: e.target.value.trim() })}
              className={fieldClass}
            />
            <datalist id="audit-entity-types">
              {ENTITY_TYPE_HINTS.map((v) => (
                <option key={v} value={v} />
              ))}
            </datalist>
          </label>
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Action
            <select
              value={action}
              onChange={(e) => update({ action: e.target.value })}
              className={fieldClass}
            >
              <option value="">Any action</option>
              {ACTIONS.map((v) => (
                <option key={v} value={v}>
                  {labelize(v.toLowerCase())}
                </option>
              ))}
            </select>
          </label>
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Actor type
            <select
              value={actorType}
              onChange={(e) => update({ actor_type: e.target.value })}
              className={fieldClass}
            >
              <option value="">Any actor</option>
              {ACTOR_TYPES.map((v) => (
                <option key={v} value={v}>
                  {labelize(v)}
                </option>
              ))}
            </select>
          </label>
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            From
            <input
              type="date"
              value={from}
              onChange={(e) => update({ from: e.target.value })}
              className={fieldClass}
            />
          </label>
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            To
            <input
              type="date"
              value={to}
              onChange={(e) => update({ to: e.target.value })}
              className={fieldClass}
            />
          </label>
          <div className="flex items-center gap-3">
            <button
              type="button"
              disabled={!(entityType || action || actorType || from || to)}
              onClick={() =>
                update({ entity_type: '', action: '', actor_type: '', from: '', to: '' })
              }
              className="whitespace-nowrap rounded-md border border-line bg-surface px-2.5 py-1.5 text-sm font-medium text-ink hover:bg-surface-muted disabled:cursor-not-allowed disabled:opacity-50"
            >
              Reset filters
            </button>
            <UpdatingIndicator active={query.isFetching && !query.isPending} />
          </div>
        </form>

        <QueryContent
          query={query}
          loadingLabel="Loading audit log…"
          insetError
          isEmpty={(data) => data.items.length === 0}
          empty={<EmptyState title="No audit entries match these filters." />}
        >
          {(data) => (
            <>
              <DataTable caption="Audit log entries, newest first">
                <thead>
                  <tr>
                    <th scope="col" className={thClass}>
                      Time
                    </th>
                    <th scope="col" className={thClass}>
                      Action
                    </th>
                    <th scope="col" className={thClass}>
                      Entity
                    </th>
                    <th scope="col" className={thClass}>
                      Actor (demo attribution)
                    </th>
                    <th scope="col" className={thClass}>
                      Reason
                    </th>
                    <th scope="col" className={thClass}>
                      State
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((entry) => {
                    const open = expanded.has(entry.id);
                    const detailId = `audit-${entry.id}`;
                    return (
                      <Fragment key={entry.id}>
                        <tr>
                          <td className={`${tdClass} whitespace-nowrap`}>
                            {formatDateTime(entry.created_at)}
                          </td>
                          <td className={tdClass}>{entry.action}</td>
                          <td className={tdClass}>{labelize(entry.entity_type)}</td>
                          <td className={tdClass}>{entry.actor_label}</td>
                          <td className={tdClass}>{entry.reason ?? '—'}</td>
                          <td className={tdClass}>
                            <button
                              type="button"
                              aria-expanded={open}
                              aria-controls={detailId}
                              onClick={() => toggle(entry.id)}
                              className="whitespace-nowrap text-sm font-medium text-primary-ink hover:underline"
                            >
                              {open ? 'Hide' : 'Show'} before/after
                              <span className="sr-only"> for {entry.action}</span>
                            </button>
                          </td>
                        </tr>
                        {open ? (
                          <tr id={detailId}>
                            <td colSpan={6} className="border-b border-line bg-surface-muted p-3">
                              <div className="grid gap-4 md:grid-cols-2">
                                <StateTable caption="Before" state={entry.before_state} />
                                <StateTable caption="After" state={entry.after_state} />
                              </div>
                            </td>
                          </tr>
                        ) : null}
                      </Fragment>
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
    </div>
  );
}
