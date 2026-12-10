import { EmptyState } from '../../components/common/QueryState';
import { reasonText } from '../../components/common/reasonCodes';
import { formatDate, formatQuantity } from '../../lib/format';
import type { RedistributionOptions } from '../../types/api';
import { CandidateCard } from './CandidateCard';
import { Fact } from './candidateParts';
import { StrategyComparison } from './StrategyComparison';

type Recipient = RedistributionOptions['recipient'];

/** Flags the API reports through reason codes or warnings, wherever it attaches them. */
function recipientFlags({ recipient, candidates, meta }: RedistributionOptions): {
  noGap: boolean;
  insufficient: boolean;
} {
  return {
    noGap:
      recipient.recipient_gap === 0 ||
      meta.reason_codes.includes('NO_RECIPIENT_GAP') ||
      candidates.some((c) => c.reason_codes.includes('NO_RECIPIENT_GAP')),
    insufficient:
      meta.reason_codes.includes('DATA_INSUFFICIENT') ||
      meta.warnings.some((w) => w.code === 'DATA_INSUFFICIENT'),
  };
}

function RecipientSummary({ recipient, unit }: { recipient: Recipient; unit: string }) {
  return (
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
          {recipient.projected_stockout_date ? formatDate(recipient.projected_stockout_date) : '—'}
        </Fact>
        <Fact label="Recipient gap">
          {formatQuantity(recipient.recipient_gap)} {unit}
        </Fact>
        <Fact label="Horizon">{recipient.horizon_days} days</Fact>
      </dl>
    </section>
  );
}

/** Recipient position, donor candidates in API rank order, and the strategy comparison. */
export function RedistributionResult({
  data,
  facilityId,
  medicineId,
  horizon,
}: {
  data: RedistributionOptions;
  facilityId: string;
  medicineId: string;
  horizon: number | '';
}) {
  const { recipient, candidates, meta } = data;
  const unit = recipient.medicine.base_unit;
  const { noGap, insufficient } = recipientFlags(data);
  return (
    <div className="space-y-4 p-4">
      <RecipientSummary recipient={recipient} unit={unit} />
      {insufficient ? (
        <p role="status" className="rounded-md border border-warning/50 bg-warning/10 p-3 text-sm">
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
            Each donor's protected stock, reservations and transport limits are applied by the API;
            the reasons shown explain why a donor is feasible or not.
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
