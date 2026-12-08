import type { ReactNode } from 'react';
import { Link, useParams } from 'react-router';

import { ActionPanel, type ActionDef } from '../../components/common/ActionPanel';
import {
  Card,
  DataTable,
  linkClass,
  tdClass,
  tdNumClass,
  thClass,
  thNumClass,
} from '../../components/common/DataTable';
import { PageHeader } from '../../components/common/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../../components/common/QueryState';
import { StatusBadge } from '../../components/common/StatusBadge';
import { labelize, medicineLabel } from '../../components/common/labels';
import { reasonText } from '../../components/common/reasonCodes';
import { HistoryTimeline, TransferStatusBadge } from '../../components/common/workflowUi';
import { formatDateTime, useDemoActions } from '../../lib/workflow';
import type { ApiError } from '../../lib/api/client';
import { useTransfer, useTransferAction } from '../../lib/api/workflow';
import { formatDate, formatQuantity } from '../../lib/format';
import { TRANSFER_TRANSITIONS } from '../../lib/transitions';
import type { SeededEvidence, TransferAction, TransferDetail } from '../../types/api';

const ACTION_DEFS: Record<TransferAction, ActionDef> = {
  approve: {
    key: 'approve',
    label: 'Approve (simulated)',
    variant: 'primary',
    title: 'Approve transfer proposal',
    description:
      'The API will revalidate current stock, then reserve the proposed batches for this transfer.',
    confirmLabel: 'Approve (simulated)',
    reason: 'optional',
    successMessage: 'Transfer approved (simulated). Stock is now reserved.',
  },
  reject: {
    key: 'reject',
    label: 'Reject (simulated)',
    variant: 'danger',
    title: 'Reject transfer proposal',
    description: 'The proposal will be closed. A reason is recorded in the audit history.',
    confirmLabel: 'Reject (simulated)',
    reason: 'required',
    successMessage: 'Transfer rejected (simulated).',
  },
  cancel: {
    key: 'cancel',
    label: 'Cancel (simulated)',
    variant: 'danger',
    title: 'Cancel transfer proposal',
    description: 'Any reservations will be released. A reason is recorded in the audit history.',
    confirmLabel: 'Cancel transfer (simulated)',
    reason: 'required',
    successMessage: 'Transfer cancelled (simulated).',
  },
  'dispatch-simulated': {
    key: 'dispatch-simulated',
    label: 'Dispatch (simulated)',
    variant: 'primary',
    title: 'Dispatch transfer',
    description:
      'Donor stock is deducted in the demo ledger and the transfer is marked in transit.',
    confirmLabel: 'Dispatch (simulated)',
    successMessage: 'Transfer dispatched (simulated).',
  },
  'receive-simulated': {
    key: 'receive-simulated',
    label: 'Receive (simulated)',
    variant: 'primary',
    title: 'Receive transfer',
    description: 'Stock is added to the recipient in the demo ledger.',
    confirmLabel: 'Receive (simulated)',
    successMessage: 'Transfer received (simulated). Recipient stock updated.',
  },
};

function isSeededEvidence(evidence: TransferDetail['evidence']): evidence is SeededEvidence {
  return 'seeded' in evidence && evidence.seeded === true;
}

/** D-059: seeded history has no engine evidence, so no candidate figures are shown or invented. */
function EvidenceBody({ evidence }: { evidence: TransferDetail['evidence'] }) {
  if (isSeededEvidence(evidence)) {
    return (
      <div className="space-y-1 p-4 text-sm">
        <p className="font-medium">Seeded demo history record</p>
        <p className="text-ink-muted">{evidence.note}</p>
        <p className="text-ink-muted">
          No donor-candidate figures were recorded for this transfer.
        </p>
      </div>
    );
  }
  return (
    <>
      <dl className="grid grid-cols-2 gap-4 p-4 sm:grid-cols-3 lg:grid-cols-4">
        <Fact label="Donor available before">
          {formatQuantity(evidence.donor_usable_available_before)}
        </Fact>
        <Fact label="Donor protected stock">
          {evidence.donor_protected_quantity === null
            ? 'Unknown'
            : formatQuantity(evidence.donor_protected_quantity)}
        </Fact>
        <Fact label="Donor surplus">{formatQuantity(evidence.donor_surplus)}</Fact>
        <Fact label="Donor available after">
          {formatQuantity(evidence.donor_usable_available_after)}
        </Fact>
        <Fact label="Units rescued from expiry">
          {formatQuantity(evidence.units_rescued_from_expiry)}
        </Fact>
        <Fact label="Timing">
          {evidence.is_preventive ? 'Preventive' : 'Arrives after projected stockout'}
        </Fact>
      </dl>
      {evidence.reason_codes.length > 0 ? (
        <ul className="list-disc px-9 pb-4 text-sm">
          {evidence.reason_codes.map((code) => (
            <li key={code}>{reasonText(code)}</li>
          ))}
        </ul>
      ) : null}
    </>
  );
}

function notFound(error: ApiError): string | undefined {
  return error.status === 404 ? 'This transfer could not be found.' : undefined;
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs uppercase tracking-wide text-ink-muted">{label}</dt>
      <dd className="mt-0.5 text-sm font-medium">{children}</dd>
    </div>
  );
}

export function TransferDetailPage() {
  const { transferId = '' } = useParams();
  const query = useTransfer(transferId);
  const mutation = useTransferAction(transferId);
  const demo = useDemoActions();

  if (query.isPending) return <LoadingState label="Loading transfer…" />;
  if (query.isError) {
    return (
      <div>
        <PageHeader title="Transfer" />
        <ErrorState
          error={query.error}
          onRetry={() => void query.refetch()}
          messageFor={notFound}
        />
        <p className="mt-4 text-sm">
          <Link to="/transfers" className={linkClass}>
            Back to approvals
          </Link>
        </p>
      </div>
    );
  }

  const t = query.data;
  const unit = t.medicine.base_unit;
  const actions = TRANSFER_TRANSITIONS[t.status].map((a) => ACTION_DEFS[a]);

  return (
    <div className="space-y-5">
      <p className="text-sm">
        <Link to="/transfers" className={linkClass}>
          Approvals
        </Link>
        <span aria-hidden="true" className="text-ink-muted">
          {' / '}
        </span>
        <span className="text-ink-muted">{t.proposal_code}</span>
      </p>
      <PageHeader
        title={`Transfer ${t.proposal_code}`}
        description={`${medicineLabel(t.medicine)}: ${t.donor.name} to ${t.recipient.name}`}
      />

      <Card label="Actions">
        <h2 className="border-b border-line px-4 py-3 text-base font-semibold">Actions</h2>
        <ActionPanel
          actions={actions}
          enabled={demo.enabled}
          disabledReason={demo.reason}
          pending={mutation.isPending}
          error={mutation.error}
          resetError={() => mutation.reset()}
          perform={(key, reason) => {
            const action = key as TransferAction;
            const body =
              action === 'approve'
                ? reason
                  ? { comment: reason }
                  : {}
                : action === 'reject' || action === 'cancel'
                  ? { reason }
                  : {};
            return mutation.mutateAsync({ action, body });
          }}
          emptyText={`No further actions: this transfer is ${labelize(t.status).toLowerCase()}.`}
        />
      </Card>

      <Card label="Summary">
        <h2 className="border-b border-line px-4 py-3 text-base font-semibold">Summary</h2>
        <dl className="grid grid-cols-2 gap-4 p-4 sm:grid-cols-3 lg:grid-cols-4">
          <Fact label="Status">
            <TransferStatusBadge status={t.status} />
          </Fact>
          <Fact label="Donor">{t.donor.name}</Fact>
          <Fact label="Recipient">{t.recipient.name}</Fact>
          <Fact label="Quantity">
            <span className="tabular">
              {formatQuantity(t.proposed_quantity)} {unit}
            </span>
          </Fact>
          <Fact label="Transport">{t.estimated_transport_days} days</Fact>
          <Fact label="Proposed arrival">{formatDate(t.proposed_arrival_date)}</Fact>
          <Fact label="Expected arrival">
            {t.expected_arrival_date ? formatDate(t.expected_arrival_date) : '—'}
          </Fact>
          <Fact label="Created">{formatDateTime(t.created_at)}</Fact>
          <Fact label="Reviewed by">{t.reviewed_by_label ?? '—'}</Fact>
          <Fact label="Reviewed at">{t.reviewed_at ? formatDateTime(t.reviewed_at) : '—'}</Fact>
          <Fact label="Algorithm">{t.algorithm_version}</Fact>
        </dl>
        <p className="border-t border-line px-4 py-3 text-sm">{t.decision_summary}</p>
        {t.notes ? <p className="px-4 pb-3 text-sm">Notes: {t.notes}</p> : null}
      </Card>

      <Card label="Revalidation">
        <h2 className="border-b border-line px-4 py-3 text-base font-semibold">
          Revalidation result
        </h2>
        {t.revalidation ? (
          <div className="space-y-2 p-4 text-sm">
            <StatusBadge
              tone={t.revalidation.passed ? 'success' : 'critical'}
              label={t.revalidation.passed ? 'Passed' : 'Failed'}
            />
            <p className="text-ink-muted">Checked {formatDateTime(t.revalidation.checked_at)}</p>
            {t.revalidation.reason_codes.length > 0 ? (
              <ul className="list-disc pl-5">
                {t.revalidation.reason_codes.map((code) => (
                  <li key={code}>{reasonText(code)}</li>
                ))}
              </ul>
            ) : null}
          </div>
        ) : (
          <EmptyState title="No current revalidation for this status." />
        )}
      </Card>

      <Card label="Items">
        <h2 className="border-b border-line px-4 py-3 text-base font-semibold">Items</h2>
        <DataTable caption="Batches in this transfer">
          <thead>
            <tr>
              <th scope="col" className={thClass}>
                Batch
              </th>
              <th scope="col" className={thClass}>
                Expiry at proposal
              </th>
              <th scope="col" className={thNumClass}>
                Quantity
              </th>
            </tr>
          </thead>
          <tbody>
            {t.items.map((item) => (
              <tr key={item.id}>
                <td className={tdClass}>
                  <Link
                    to={`/inventory/batches/${encodeURIComponent(item.inventory_batch_id)}`}
                    className={linkClass}
                  >
                    {item.batch_number}
                  </Link>
                </td>
                <td className={tdClass}>{formatDate(item.expiry_date_at_proposal)}</td>
                <td className={tdNumClass}>{formatQuantity(item.quantity)}</td>
              </tr>
            ))}
          </tbody>
        </DataTable>
      </Card>

      <Card label="Evidence">
        <h2 className="border-b border-line px-4 py-3 text-base font-semibold">
          Evidence (donor candidate at proposal)
        </h2>
        <EvidenceBody evidence={t.evidence} />
      </Card>

      <Card label="Reservations">
        <h2 className="border-b border-line px-4 py-3 text-base font-semibold">Reservations</h2>
        {t.reservations.length === 0 ? (
          <EmptyState title="No reservations for this transfer." />
        ) : (
          <DataTable caption="Stock reservations for this transfer">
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
              {t.reservations.map((r) => (
                <tr key={r.id}>
                  <td className={tdClass}>{r.proposal_code}</td>
                  <td className={tdNumClass}>{formatQuantity(r.quantity)}</td>
                  <td className={tdClass}>{labelize(r.status)}</td>
                  <td className={tdClass}>{formatDateTime(r.created_at)}</td>
                  <td className={tdClass}>{r.released_at ? formatDateTime(r.released_at) : '—'}</td>
                </tr>
              ))}
            </tbody>
          </DataTable>
        )}
      </Card>

      <Card label="History">
        <h2 className="px-4 py-3 text-base font-semibold">History</h2>
        <HistoryTimeline entries={t.history} />
      </Card>
    </div>
  );
}
