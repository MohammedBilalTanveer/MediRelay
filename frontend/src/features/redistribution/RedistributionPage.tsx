import { type ReactNode } from 'react';
import { useSearchParams } from 'react-router';

import { Card, fieldClass } from '../../components/common/DataTable';
import { PageHeader } from '../../components/common/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../../components/common/QueryState';
import { medicineLabel } from '../../components/common/labels';
import { reasonText } from '../../components/common/reasonCodes';
import { useRedistributionOptions } from '../../lib/api/decisions';
import { useFacilities, useMedicines } from '../../lib/api/inventory';
import { formatDate, formatQuantity } from '../../lib/format';
import { parseOptionalBoundedIntegerParam } from '../../lib/url-params';
import { CandidateCard } from './CandidateCard';
import { Fact } from './candidateParts';
import { CriticalShortcuts } from './CriticalShortcuts';
import { StrategyComparison } from './StrategyComparison';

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
