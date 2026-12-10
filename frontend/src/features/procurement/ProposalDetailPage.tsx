import { useState, type ReactNode } from 'react';
import { Link, useParams } from 'react-router';

import { ActionPanel, type ActionDef } from '../../components/common/ActionPanel';
import { Card, fieldClass, linkClass } from '../../components/common/DataTable';
import { PageHeader } from '../../components/common/PageHeader';
import { ErrorState, LoadingState } from '../../components/common/QueryState';
import { reasonText } from '../../components/common/reasonCodes';
import { HistoryTimeline, ProcurementStatusBadge } from '../../components/common/workflowUi';
import { formatDateTime, useDemoActions } from '../../lib/workflow';
import { labelize, medicineLabel } from '../../components/common/labels';
import type { ApiError } from '../../lib/api/client';
import { useMeta } from '../../lib/api/system';
import { useProposal, useProposalAction } from '../../lib/api/workflow';
import { formatDate, formatQuantity } from '../../lib/format';
import { decisionBody, PROCUREMENT_TRANSITIONS } from '../../lib/transitions';
import type { ProcurementAction, ProcurementProposal } from '../../types/api';

const ACTION_DEFS: Record<ProcurementAction, ActionDef> = {
  approve: {
    key: 'approve',
    label: 'Approve (simulated)',
    variant: 'primary',
    title: 'Approve procurement proposal',
    description: 'The proposal is marked approved. No order is placed yet.',
    confirmLabel: 'Approve (simulated)',
    reason: 'optional',
    successMessage: 'Procurement proposal approved (simulated).',
  },
  reject: {
    key: 'reject',
    label: 'Reject (simulated)',
    variant: 'danger',
    title: 'Reject procurement proposal',
    description: 'The proposal will be closed. A reason is recorded in the audit history.',
    confirmLabel: 'Reject (simulated)',
    reason: 'required',
    successMessage: 'Procurement proposal rejected (simulated).',
  },
  cancel: {
    key: 'cancel',
    label: 'Cancel (simulated)',
    variant: 'danger',
    title: 'Cancel procurement proposal',
    description: 'The proposal will be cancelled. A reason is recorded in the audit history.',
    confirmLabel: 'Cancel proposal (simulated)',
    reason: 'required',
    successMessage: 'Procurement proposal cancelled (simulated).',
  },
  'order-simulated': {
    key: 'order-simulated',
    label: 'Mark ordered (simulated)',
    variant: 'primary',
    title: 'Mark as ordered',
    description:
      'A simulated inbound shipment is created in the demo data using the supplier lead time.',
    confirmLabel: 'Mark ordered (simulated)',
    successMessage:
      'Procurement marked as ordered (simulated). A simulated inbound shipment exists.',
  },
  'receive-simulated': {
    key: 'receive-simulated',
    label: 'Receive (simulated)',
    variant: 'primary',
    title: 'Receive procurement',
    description: 'A new batch is created in the demo ledger with the details below.',
    confirmLabel: 'Receive (simulated)',
    successMessage: 'Procurement received (simulated). A new batch was added to stock.',
  },
};

function notFound(error: ApiError): string | undefined {
  return error.status === 404 ? 'This proposal could not be found.' : undefined;
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs uppercase tracking-wide text-ink-muted">{label}</dt>
      <dd className="mt-0.5 text-sm font-medium">{children}</dd>
    </div>
  );
}

interface ReceiveDraft {
  batchNumber: string;
  expiresOn: string;
  manufacturedOn: string;
}

const FIELD_LABEL = 'flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium';

function ReceiveFields({
  draft,
  businessDate,
  onChange,
}: {
  draft: ReceiveDraft;
  businessDate: string;
  onChange: (patch: Partial<ReceiveDraft>) => void;
}) {
  return (
    <fieldset className="space-y-3">
      <legend className="sr-only">Received batch details</legend>
      <label className={FIELD_LABEL}>
        Batch number
        <input
          value={draft.batchNumber}
          onChange={(e) => onChange({ batchNumber: e.target.value })}
          maxLength={64}
          className={fieldClass}
        />
      </label>
      <label className={FIELD_LABEL}>
        Expires on
        <input
          type="date"
          value={draft.expiresOn}
          min={businessDate}
          onChange={(e) => onChange({ expiresOn: e.target.value })}
          className={fieldClass}
        />
      </label>
      <p className="-mt-2 text-xs text-ink-muted">
        Must be after the business date
        {businessDate ? ` (${formatDate(businessDate)})` : ''}.
      </p>
      <label className={FIELD_LABEL}>
        Manufactured on (optional)
        <input
          type="date"
          value={draft.manufacturedOn}
          onChange={(e) => onChange({ manufacturedOn: e.target.value })}
          className={fieldClass}
        />
      </label>
    </fieldset>
  );
}

function receiveBody(draft: ReceiveDraft) {
  return {
    batch_number: draft.batchNumber.trim(),
    expires_on: draft.expiresOn,
    ...(draft.manufacturedOn ? { manufactured_on: draft.manufacturedOn } : {}),
  };
}

function ProposalSummary({ p }: { p: ProcurementProposal }) {
  const unit = p.medicine.base_unit;
  return (
    <Card label="Summary">
      <h2 className="border-b border-line px-4 py-3 text-base font-semibold">Summary</h2>
      <dl className="grid grid-cols-2 gap-4 p-4 sm:grid-cols-3 lg:grid-cols-4">
        <Fact label="Status">
          <ProcurementStatusBadge status={p.status} />
        </Fact>
        <Fact label="Facility">{p.facility.name}</Fact>
        <Fact label="Requested quantity">
          <span className="tabular">
            {formatQuantity(p.requested_quantity)} {unit}
          </span>
        </Fact>
        <Fact label="Recommended quantity">
          <span className="tabular">
            {p.recommended_quantity === null
              ? '—'
              : `${formatQuantity(p.recommended_quantity)} ${unit}`}
          </span>
        </Fact>
        <Fact label="Supplier">{p.supplier?.name ?? '—'}</Fact>
        <Fact label="Lead time">
          {p.estimated_lead_time_days === null ? 'Unknown' : `${p.estimated_lead_time_days} days`}
        </Fact>
        <Fact label="Created">{formatDateTime(p.created_at)}</Fact>
        <Fact label="Reviewed by">{p.reviewed_by_label ?? '—'}</Fact>
        <Fact label="Reviewed at">{p.reviewed_at ? formatDateTime(p.reviewed_at) : '—'}</Fact>
      </dl>
      <p className="border-t border-line px-4 py-3 text-sm">{p.reason_summary}</p>
      {p.evidence.reason_codes.length > 0 ? (
        <ul className="list-disc px-9 pb-4 text-sm">
          {p.evidence.reason_codes.map((code) => (
            <li key={code}>{reasonText(code)}</li>
          ))}
        </ul>
      ) : null}
    </Card>
  );
}

function ProposalLoadError({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  return (
    <div>
      <PageHeader title="Procurement proposal" />
      <ErrorState error={error} onRetry={onRetry} messageFor={notFound} />
      <p className="mt-4 text-sm">
        <Link to="/procurement/proposals" className={linkClass}>
          Back to proposals
        </Link>
      </p>
    </div>
  );
}

export function ProposalDetailPage() {
  const { proposalId = '' } = useParams();
  const query = useProposal(proposalId);
  const mutation = useProposalAction(proposalId);
  const demo = useDemoActions();
  const meta = useMeta();
  const [receive, setReceive] = useState<ReceiveDraft>({
    batchNumber: '',
    expiresOn: '',
    manufacturedOn: '',
  });

  if (query.isPending) return <LoadingState label="Loading proposal…" />;
  if (query.isError) {
    return <ProposalLoadError error={query.error} onRetry={() => void query.refetch()} />;
  }

  const p = query.data;
  const businessDate = meta.data?.business_date ?? '';
  const actions = PROCUREMENT_TRANSITIONS[p.status].map((a) => ACTION_DEFS[a]);
  const receiveValid =
    receive.batchNumber.trim().length > 0 &&
    businessDate !== '' &&
    receive.expiresOn > businessDate;
  const updateReceive = (patch: Partial<ReceiveDraft>) =>
    setReceive((current) => ({ ...current, ...patch }));

  return (
    <div className="space-y-5">
      <p className="text-sm">
        <Link to="/procurement/proposals" className={linkClass}>
          Procurement proposals
        </Link>
        <span aria-hidden="true" className="text-ink-muted">
          {' / '}
        </span>
        <span className="text-ink-muted">{p.proposal_code}</span>
      </p>
      <PageHeader
        title={`Procurement ${p.proposal_code}`}
        description={`${medicineLabel(p.medicine)} for ${p.facility.name}`}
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
          emptyText={`No further actions: this proposal is ${labelize(p.status).toLowerCase()}.`}
          extra={(key) =>
            key === 'receive-simulated'
              ? {
                  valid: receiveValid,
                  node: (
                    <ReceiveFields
                      draft={receive}
                      businessDate={businessDate}
                      onChange={updateReceive}
                    />
                  ),
                }
              : null
          }
          perform={(key, reason) => {
            const action = key as ProcurementAction;
            const body =
              action === 'receive-simulated' ? receiveBody(receive) : decisionBody(action, reason);
            return mutation.mutateAsync({ action, body });
          }}
        />
      </Card>

      <ProposalSummary p={p} />

      <Card label="History">
        <h2 className="px-4 py-3 text-base font-semibold">History</h2>
        <HistoryTimeline entries={p.history} />
      </Card>
    </div>
  );
}
