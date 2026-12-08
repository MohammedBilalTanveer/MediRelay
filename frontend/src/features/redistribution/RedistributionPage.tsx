import { useState, type ReactNode } from 'react';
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
import { EmptyState, ErrorState, LoadingState } from '../../components/common/QueryState';
import { StatusBadge } from '../../components/common/StatusBadge';
import { reasonText } from '../../components/common/reasonCodes';
import { ActionButton } from '../../components/common/workflowUi';
import { useDemoActions } from '../../lib/workflow';
import { useRedistributionOptions } from '../../lib/api/decisions';
import { useStockoutRisks } from '../../lib/api/analytics';
import { RiskBadge } from '../../components/common/RiskBadge';
import { useFacilities, useMedicines } from '../../lib/api/inventory';
import { useCreateTransfer } from '../../lib/api/workflow';
import { formatDate, formatQuantity } from '../../lib/format';
import { parseOptionalBoundedIntegerParam } from '../../lib/url-params';
import { StrategyComparison } from './StrategyComparison';
import type { DonorCandidate, RedistributionRecipient } from '../../types/api';
import { medicineLabel } from '../../components/common/labels';

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-semibold uppercase tracking-wide text-ink-muted">{label}</dt>
      <dd className="tabular mt-0.5 text-sm text-ink">{children}</dd>
    </div>
  );
}

export function CandidateBadges({
  status,
  isPreventive,
}: {
  status: 'feasible' | 'rejected';
  isPreventive: boolean;
}) {
  return (
    <div className="flex flex-wrap gap-1.5">
      <StatusBadge
        tone={status === 'feasible' ? 'success' : 'critical'}
        label={status === 'feasible' ? 'Feasible' : 'Rejected'}
      />
      {status === 'feasible' ? (
        <StatusBadge
          tone={isPreventive ? 'info' : 'warning'}
          label={isPreventive ? 'Preventive' : 'Arrives after projected stockout'}
        />
      ) : null}
    </div>
  );
}

export function ReasonList({
  codes,
  warnings = [],
}: {
  codes: string[];
  warnings?: { code: string; message: string }[];
}) {
  if (codes.length === 0 && warnings.length === 0) return null;
  return (
    <ul className="list-disc space-y-0.5 pl-5 text-sm">
      {codes.map((code) => (
        <li key={code}>{reasonText(code)}</li>
      ))}
      {warnings.map((warning) => (
        <li key={`w:${warning.code}`}>
          <span className="font-medium">Warning:</span>{' '}
          {warning.message || reasonText(warning.code)}
        </li>
      ))}
    </ul>
  );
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
        disabledReason={
          demo.enabled
            ? items.length === 0
              ? 'No batch allocation to propose'
              : null
            : demo.reason
        }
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

function CandidateCard({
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

/** Shown before a recipient is chosen: critical pairs the API ranks first, one click to load. */
function CriticalShortcuts({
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

export function RedistributionPage() {
  const [params, setParams] = useSearchParams();
  const facilityId = params.get('facility_id') ?? '';
  const medicineId = params.get('medicine_id') ?? '';
  const horizon = parseOptionalBoundedIntegerParam(params.get('horizon_days'), 7, 90);

  function update(changes: Record<string, string>) {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    setParams(next, { replace: true });
  }

  const facilities = useFacilities({ page_size: 100 });
  const medicines = useMedicines({ page_size: 100 });
  const query = useRedistributionOptions({
    recipient_facility_id: facilityId,
    medicine_id: medicineId,
    horizon_days: horizon,
  });

  let body: ReactNode;
  if (!facilityId || !medicineId) {
    body = (
      <>
        <EmptyState
          title="No recipient selected."
          hint="Choose a recipient facility and a medicine, or pick a critical shortage below."
        />
        <CriticalShortcuts
          onPick={(facility, medicine) => update({ facility_id: facility, medicine_id: medicine })}
        />
      </>
    );
  } else if (query.isPending) {
    body = <LoadingState label="Loading redistribution options…" variant="panel" />;
  } else if (query.isError) {
    body = (
      <div className="p-4">
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      </div>
    );
  } else {
    const { recipient, candidates, meta } = query.data;
    const unit = recipient.medicine.base_unit;
    const noGap =
      recipient.recipient_gap === 0 ||
      meta.reason_codes.includes('NO_RECIPIENT_GAP') ||
      candidates.some((c) => c.reason_codes.includes('NO_RECIPIENT_GAP'));
    const insufficient =
      meta.reason_codes.includes('DATA_INSUFFICIENT') ||
      meta.warnings.some((w) => w.code === 'DATA_INSUFFICIENT');
    body = (
      <div className="space-y-4 p-4">
        <section aria-label="Recipient summary">
          <h2 className="text-base font-semibold">
            Recipient: {recipient.facility.name} — {recipient.medicine.name}{' '}
            {recipient.medicine.strength}
          </h2>
          <dl className="mt-3 grid grid-cols-2 gap-4 md:grid-cols-5">
            <Fact label="Usable available">
              {formatQuantity(recipient.usable_available_quantity)} {unit}
            </Fact>
            <Fact label="Adjusted ADC">
              {recipient.adjusted_adc === null ? '—' : recipient.adjusted_adc.toFixed(2)}
            </Fact>
            <Fact label="Projected stockout">
              {recipient.projected_stockout_date
                ? formatDate(recipient.projected_stockout_date)
                : '—'}
            </Fact>
            <Fact label="Recipient gap">
              {formatQuantity(recipient.recipient_gap)} {unit}
            </Fact>
            <Fact label="Horizon">{recipient.horizon_days} days</Fact>
          </dl>
        </section>
        {insufficient ? (
          <p
            role="status"
            className="rounded-md border border-warning/50 bg-warning/10 p-3 text-sm"
          >
            Insufficient data: {reasonText('DATA_INSUFFICIENT')}
          </p>
        ) : null}
        {noGap ? (
          <p role="status" className="rounded-md border border-line bg-surface-muted p-3 text-sm">
            {reasonText('NO_RECIPIENT_GAP')} No transfer is needed.
          </p>
        ) : null}
        {candidates.length === 0 ? (
          <EmptyState title="No donor candidates were returned." />
        ) : (
          <section aria-label="Donor candidates">
            <h2 className="text-base font-semibold">Donor candidates ({candidates.length})</h2>
            <p className="mb-2 text-sm text-ink-muted">
              Each donor's protected stock, reservations and transport limits are applied by the
              API; the reasons shown explain why a donor is feasible or not.
            </p>
            <ol className="space-y-3">
              {candidates.map((candidate) => (
                <CandidateCard
                  key={candidate.donor.id}
                  candidate={candidate}
                  unit={unit}
                  recipient={recipient}
                />
              ))}
            </ol>
          </section>
        )}
        <StrategyComparison
          key={`${facilityId}:${medicineId}:${horizon}`}
          recipientFacilityId={facilityId}
          medicineId={medicineId}
          horizonDays={horizon}
          unit={unit}
        />
        <p className="text-xs text-ink-muted">
          As of {formatDate(meta.as_of)} · algorithm {meta.algorithm_version}
        </p>
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="Redistribution"
        description="Match facilities with shortages to eligible donor batches while protecting donor reserves. Donors are shown in the order ranked by the API."
      />
      <Card label="Redistribution">
        <form
          role="search"
          aria-label="Choose recipient"
          onSubmit={(event) => event.preventDefault()}
          className="flex flex-wrap items-end gap-3 border-b border-line bg-surface-subtle p-4"
        >
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Recipient facility
            <select
              value={facilityId}
              onChange={(event) => update({ facility_id: event.target.value })}
              className={fieldClass}
            >
              <option value="">Select a facility</option>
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
              <option value="">Select a medicine</option>
              {medicines.data?.items.map((m) => (
                <option key={m.id} value={m.id}>
                  {medicineLabel(m)}
                </option>
              ))}
            </select>
          </label>
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Horizon (days)
            <input
              type="number"
              min={7}
              max={180}
              value={horizon}
              placeholder="30"
              onChange={(event) => update({ horizon_days: event.target.value })}
              className={`${fieldClass} w-24`}
            />
          </label>
        </form>
        {body}
      </Card>
    </div>
  );
}
