import { useState, type ReactNode } from 'react';
import { Link, useParams } from 'react-router';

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
import { ConfirmDialog, SuccessMessage } from '../../components/common/ConfirmDialog';
import { PageHeader } from '../../components/common/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../../components/common/QueryState';
import { labelize, medicineLabel } from '../../components/common/labels';
import { BatchStatusBadge } from '../../components/common/RiskBadge';
import { StatusBadge } from '../../components/common/StatusBadge';
import { ActionButton } from '../../components/common/workflowUi';
import type { ApiError } from '../../lib/api/client';
import { useBatch } from '../../lib/api/inventory';
import { useChangeBatchStatus } from '../../lib/api/workflow';
import { allowedBatchStatuses, useDemoActions } from '../../lib/workflow';
import { formatDate, formatQuantity } from '../../lib/format';
import type { BatchRow, BatchStatus } from '../../types/api';
import { describeExpiry } from './expiry';

function batchErrorMessage(error: ApiError): string | undefined {
  if (error.status === 404) return 'This batch could not be found.';
  return undefined;
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs uppercase tracking-wide text-ink-muted">{label}</dt>
      <dd className="mt-0.5 text-sm font-medium">{children}</dd>
    </div>
  );
}

function formatDateTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return `${formatDate(iso.slice(0, 10))} ${iso.slice(11, 16)} UTC`;
}

function signed(value: number): string {
  return value > 0 ? `+${formatQuantity(value)}` : formatQuantity(value);
}

function ChangeStatusControl({ batch }: { batch: BatchRow }) {
  const options = allowedBatchStatuses(batch.status);
  const [open, setOpen] = useState(false);
  const [target, setTarget] = useState<BatchStatus | ''>('');
  const [notice, setNotice] = useState<string | null>(null);
  const mutation = useChangeBatchStatus(batch.id);
  const demo = useDemoActions();

  return (
    <Card label="Change status">
      <h2 className="border-b border-line px-4 py-3 text-base font-semibold">Change status</h2>
      <div className="space-y-3 p-4">
        {notice ? <SuccessMessage>{notice}</SuccessMessage> : null}
        {options.length === 0 ? (
          <p className="text-sm text-ink-muted">
            A recalled batch can never return to available stock, so no status change is offered.
          </p>
        ) : (
          <>
            <ActionButton
              disabledReason={demo.reason}
              onClick={() => {
                setNotice(null);
                setTarget('');
                setOpen(true);
              }}
            >
              Change status (simulated)
            </ActionButton>
            <p className="text-xs text-ink-muted">
              {demo.enabled
                ? 'Simulated: excluded statuses remove the batch from usable stock immediately. No real stock is touched.'
                : demo.reason}
            </p>
          </>
        )}
      </div>
      <ConfirmDialog
        open={open}
        title="Change batch status"
        description={`Batch ${batch.batch_number} is currently ${labelize(batch.status).toLowerCase()}.`}
        confirmLabel="Change status (simulated)"
        reason="required"
        extraValid={target !== ''}
        pending={mutation.isPending}
        error={mutation.error}
        onClose={() => {
          setOpen(false);
          mutation.reset();
        }}
        onConfirm={(reason) => {
          if (target === '' || !reason) return;
          mutation.mutate(
            { status: target, reason },
            {
              onSuccess: (updated) => {
                setOpen(false);
                setNotice(
                  `Batch status changed to ${labelize(updated.status).toLowerCase()} (simulated).`,
                );
              },
            },
          );
        }}
      >
        <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
          New status
          <select
            value={target}
            onChange={(e) => setTarget(e.target.value as BatchStatus | '')}
            className={fieldClass}
          >
            <option value="">Select a status</option>
            {options.map((status) => (
              <option key={status} value={status}>
                {labelize(status)}
              </option>
            ))}
          </select>
        </label>
      </ConfirmDialog>
    </Card>
  );
}

export function BatchDetailPage() {
  const { batchId = '' } = useParams();
  const query = useBatch(batchId);

  if (query.isPending) return <LoadingState label="Loading batch…" />;
  if (query.isError) {
    return (
      <div>
        <PageHeader title="Batch" />
        <ErrorState
          error={query.error}
          onRetry={() => void query.refetch()}
          messageFor={batchErrorMessage}
        />
        <p className="mt-4 text-sm">
          <Link to="/inventory" className={linkClass}>
            Back to inventory
          </Link>
        </p>
      </div>
    );
  }

  const b = query.data;
  return (
    <div className="space-y-5">
      <p className="text-sm">
        <Link to="/inventory" className={linkClass}>
          Inventory
        </Link>
        <span aria-hidden="true" className="text-ink-muted">
          {' / '}
        </span>
        <span className="text-ink-muted">{b.batch_number}</span>
      </p>
      <PageHeader
        title={`Batch ${b.batch_number}`}
        description={`${medicineLabel(b.medicine)} at ${b.facility.name}`}
      />

      <Card label="Batch facts">
        <dl className="grid grid-cols-2 gap-4 p-4 sm:grid-cols-3 lg:grid-cols-4">
          <Fact label="Facility">
            <Link to={`/facilities/${b.facility.id}`} className={linkClass}>
              {b.facility.name}
            </Link>
          </Fact>
          <Fact label="Medicine">
            {b.medicine.name}
            <span className="block text-xs font-normal text-ink-muted">
              {b.medicine.strength} · {b.medicine.dosage_form} · {b.medicine.base_unit}
            </span>
          </Fact>
          <Fact label="Status">
            <BatchStatusBadge status={b.status} />
          </Fact>
          <Fact label="Usability">
            <StatusBadge
              tone={b.is_expired ? 'critical' : b.is_usable ? 'success' : 'warning'}
              label={b.is_expired ? 'Expired' : b.is_usable ? 'Usable' : 'Not usable'}
            />
          </Fact>
          <Fact label="FEFO position">
            {b.fefo_position === null
              ? 'Not in usable FEFO sequence'
              : `Position ${b.fefo_position}`}
          </Fact>
          <Fact label="Expiry">
            {formatDate(b.expires_on)}
            <span className="tabular block text-xs font-normal text-ink-muted">
              {describeExpiry(b.days_to_expiry)}
            </span>
          </Fact>
          <Fact label="Manufactured">
            {b.manufactured_on ? formatDate(b.manufactured_on) : '—'}
          </Fact>
          <Fact label="On hand">
            <span className="tabular">{formatQuantity(b.on_hand_quantity)}</span>
          </Fact>
          <Fact label="Reserved">
            <span className="tabular">{formatQuantity(b.reserved_quantity)}</span>
          </Fact>
          <Fact label="Available">
            <span className="tabular">{formatQuantity(b.available_quantity)}</span>
          </Fact>
          <Fact label="Storage condition">{b.storage_condition_status ?? '—'}</Fact>
          <Fact label="Source reference">{b.source_reference ?? '—'}</Fact>
        </dl>
      </Card>

      <ChangeStatusControl batch={b} />

      <Card label="Reservations">
        <h2 className="border-b border-line px-4 py-3 text-base font-semibold">Reservations</h2>
        {b.reservations.length === 0 ? (
          <EmptyState title="No reservations on this batch." />
        ) : (
          <DataTable caption="Reservations on this batch">
            <thead>
              <tr>
                <th scope="col" className={thClass}>
                  Proposal
                </th>
                <th scope="col" className={thNumClass}>
                  Quantity
                </th>
                <th scope="col" className={thClass}>
                  Status
                </th>
                <th scope="col" className={thClass}>
                  Created
                </th>
                <th scope="col" className={thClass}>
                  Released
                </th>
              </tr>
            </thead>
            <tbody>
              {b.reservations.map((r) => (
                <tr key={r.id}>
                  <th scope="row" className={`${tdClass} text-left font-medium`}>
                    {r.proposal_code}
                  </th>
                  <td className={tdNumClass}>{formatQuantity(r.quantity)}</td>
                  <td className={tdClass}>{labelize(r.status)}</td>
                  <td className={`${tdClass} whitespace-nowrap`}>{formatDateTime(r.created_at)}</td>
                  <td className={`${tdClass} whitespace-nowrap`}>
                    {r.released_at ? formatDateTime(r.released_at) : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </DataTable>
        )}
      </Card>

      <Card label="Movements">
        <h2 className="border-b border-line px-4 py-3 text-base font-semibold">
          Movements <span className="text-xs font-normal text-ink-muted">(newest first)</span>
        </h2>
        {b.movements.length === 0 ? (
          <EmptyState title="No stock movements recorded for this batch." />
        ) : (
          <DataTable caption="Stock movements, newest first">
            <thead>
              <tr>
                <th scope="col" className={thClass}>
                  Business date
                </th>
                <th scope="col" className={thClass}>
                  Type
                </th>
                <th scope="col" className={thNumClass}>
                  Quantity change
                </th>
                <th scope="col" className={thClass}>
                  Reference
                </th>
                <th scope="col" className={thClass}>
                  Actor
                </th>
                <th scope="col" className={thClass}>
                  Recorded
                </th>
              </tr>
            </thead>
            <tbody>
              {b.movements.map((m) => (
                <tr key={m.id}>
                  <th scope="row" className={`${tdClass} whitespace-nowrap text-left font-medium`}>
                    {formatDate(m.business_date)}
                  </th>
                  <td className={tdClass}>{labelize(m.movement_type)}</td>
                  <td className={tdNumClass}>{signed(m.quantity_delta)}</td>
                  <td className={tdClass}>{m.reference_type ? labelize(m.reference_type) : '—'}</td>
                  <td className={tdClass}>{m.actor_label ?? '—'}</td>
                  <td className={`${tdClass} whitespace-nowrap`}>{formatDateTime(m.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </DataTable>
        )}
      </Card>
    </div>
  );
}
