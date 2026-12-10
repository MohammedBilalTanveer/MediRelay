import { useState } from 'react';
import { Link, useNavigate } from 'react-router';

import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import {
  DataTable,
  linkClass,
  tdClass,
  tdNumClass,
  thClass,
  thNumClass,
} from '../../components/common/DataTable';
import { ActionButton } from '../../components/common/workflowUi';
import { useCreateTransfer } from '../../lib/api/workflow';
import { formatDate, formatQuantity } from '../../lib/format';
import { useDemoActions } from '../../lib/workflow';
import type { DonorCandidate, RedistributionRecipient } from '../../types/api';
import { CandidateBadges, Fact, ReasonList } from './candidateParts';

function proposalBlocker(
  demo: { enabled: boolean; reason: string | null },
  itemCount: number,
): string | null {
  if (!demo.enabled) return demo.reason;
  return itemCount === 0 ? 'No batch allocation to propose' : null;
}

function CreateProposalControl({
  candidate,
  recipient,
}: {
  candidate: DonorCandidate;
  recipient: RedistributionRecipient;
}) {
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();
  const demo = useDemoActions();
  const mutation = useCreateTransfer();
  const items = candidate.batches
    .filter((b) => b.quantity > 0)
    .map((b) => ({ inventory_batch_id: b.batch_id, quantity: b.quantity }));
  return (
    <div className="flex flex-wrap items-center gap-3">
      <ActionButton
        variant="primary"
        disabledReason={proposalBlocker(demo, items.length)}
        onClick={() => setOpen(true)}
      >
        Create transfer proposal
      </ActionButton>
      <span className="text-xs text-ink-muted">
        Simulated: creates a proposal only; nothing is reserved or shipped.
      </span>
      <ConfirmDialog
        open={open}
        title="Create transfer proposal"
        description={`Propose ${formatQuantity(candidate.transfer_quantity)} ${recipient.medicine.base_unit} from ${candidate.donor.name} to ${recipient.facility.name}. The API revalidates the proposal before saving.`}
        confirmLabel="Create proposal (simulated)"
        reason="optional"
        reasonLabel="Notes"
        pending={mutation.isPending}
        error={mutation.error}
        onClose={() => {
          setOpen(false);
          mutation.reset();
        }}
        onConfirm={(notes) =>
          mutation.mutate(
            {
              donor_facility_id: candidate.donor.id,
              recipient_facility_id: recipient.facility.id,
              medicine_id: recipient.medicine.id,
              horizon_days: recipient.horizon_days,
              items,
              ...(notes ? { notes } : {}),
            },
            {
              onSuccess: (created) => {
                setOpen(false);
                void navigate(`/transfers/${encodeURIComponent(created.id)}`);
              },
            },
          )
        }
      />
    </div>
  );
}

export function CandidateCard({
  candidate,
  unit,
  recipient,
}: {
  candidate: DonorCandidate;
  unit: string;
  recipient: RedistributionRecipient;
}) {
  const c = candidate;
  return (
    <li className="rounded-[var(--radius-card)] border border-line bg-surface shadow-sm">
      <article aria-label={`Donor ${c.donor.name}`} className="space-y-3 p-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <h3 className="text-base font-semibold">{c.donor.name}</h3>
          <CandidateBadges status={c.status} isPreventive={c.is_preventive} />
        </div>
        <dl className="grid grid-cols-2 gap-4 md:grid-cols-4">
          <Fact label="Transfer quantity">
            {formatQuantity(c.transfer_quantity)} {unit}
          </Fact>
          <Fact label="Estimated arrival">
            {c.estimated_arrival_date ? formatDate(c.estimated_arrival_date) : '—'}
            {c.estimated_transport_days !== null
              ? ` (${c.estimated_transport_days} d transit)`
              : ''}
          </Fact>
          <Fact label="Donor available before">
            {formatQuantity(c.donor_usable_available_before)}
          </Fact>
          <Fact label="Donor protected stock">
            {c.donor_protected_quantity === null
              ? 'Unknown'
              : formatQuantity(c.donor_protected_quantity)}
          </Fact>
          <Fact label="Donor surplus">{formatQuantity(c.donor_surplus)}</Fact>
          <Fact label="Donor available after">
            {formatQuantity(c.donor_usable_available_after)}
          </Fact>
          <Fact label="Units rescued from expiry">
            {formatQuantity(c.units_rescued_from_expiry)}
          </Fact>
        </dl>
        <ReasonList codes={c.reason_codes} warnings={c.warnings} />
        {c.status === 'feasible' ? (
          <CreateProposalControl candidate={c} recipient={recipient} />
        ) : null}
        {c.batches.length > 0 ? (
          <details>
            <summary className="cursor-pointer text-sm font-medium text-primary-ink">
              Batch breakdown ({c.batches.length})
            </summary>
            <DataTable caption={`Batches proposed from ${c.donor.name}`}>
              <thead>
                <tr>
                  <th scope="col" className={thClass}>
                    Batch
                  </th>
                  <th scope="col" className={thClass}>
                    Expires on
                  </th>
                  <th scope="col" className={thNumClass}>
                    Available
                  </th>
                  <th scope="col" className={thNumClass}>
                    Absorbable
                  </th>
                  <th scope="col" className={thNumClass}>
                    Quantity
                  </th>
                </tr>
              </thead>
              <tbody>
                {c.batches.map((batch) => (
                  <tr key={batch.batch_id}>
                    <td className={tdClass}>
                      <Link
                        to={`/inventory/batches/${encodeURIComponent(batch.batch_id)}`}
                        className={linkClass}
                      >
                        {batch.batch_number}
                      </Link>
                    </td>
                    <td className={tdClass}>{formatDate(batch.expires_on)}</td>
                    <td className={tdNumClass}>{formatQuantity(batch.available_quantity)}</td>
                    <td className={tdNumClass}>{formatQuantity(batch.absorbable_units)}</td>
                    <td className={tdNumClass}>{formatQuantity(batch.quantity)}</td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          </details>
        ) : null}
      </article>
    </li>
  );
}
