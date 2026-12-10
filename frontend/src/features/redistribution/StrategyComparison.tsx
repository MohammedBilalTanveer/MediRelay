import type { ReactNode } from 'react';

import { Callout } from '../../components/common/Callout';
import { ErrorState, LoadingState } from '../../components/common/QueryState';
import { StatusBadge } from '../../components/common/StatusBadge';
import { reasonText } from '../../components/common/reasonCodes';
import { useCompareStrategies } from '../../lib/api/insights';
import { formatDate, formatQuantity } from '../../lib/format';
import type { StrategyPlan } from '../../types/api';

const RECOMMENDED_LABEL = 'Recommended (deterministic baseline)';

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-semibold uppercase tracking-wide text-ink-muted">{label}</dt>
      <dd className="tabular mt-0.5 text-sm text-ink">{children}</dd>
    </div>
  );
}

function planLetter(plan: StrategyPlan): string {
  return plan.code.charAt(0);
}

function PlanBadges({ plan, recommended }: { plan: StrategyPlan; recommended: boolean }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {recommended ? <StatusBadge tone="info" label={RECOMMENDED_LABEL} /> : null}
      <StatusBadge
        tone={plan.feasible ? 'success' : 'critical'}
        label={plan.feasible ? 'Feasible' : 'Not feasible'}
      />
      {plan.feasible ? (
        <StatusBadge
          tone={plan.is_preventive ? 'info' : 'warning'}
          label={plan.is_preventive ? 'Preventive' : 'Not preventive'}
        />
      ) : null}
    </div>
  );
}

function procurementArrival(plan: StrategyPlan): string {
  if (!plan.procurement) return '—';
  const arrival = plan.procurement.estimated_arrival_date;
  return arrival ? formatDate(arrival) : 'Unknown';
}

function PlanFacts({ plan, unit }: { plan: StrategyPlan; unit: string }) {
  return (
    <dl className="grid grid-cols-2 gap-3">
      <Fact label="Transfer units">
        {formatQuantity(plan.total_transfer_units)} {unit}
      </Fact>
      <Fact label="Donors used">{plan.donors_used}</Fact>
      <Fact label="Latest arrival">
        {plan.latest_arrival_date ? formatDate(plan.latest_arrival_date) : '—'}
      </Fact>
      <Fact label="Unmet after plan">
        {formatQuantity(plan.projected_unmet_units_after)} {unit}
      </Fact>
      <Fact label="Procurement">
        {plan.procurement
          ? `${formatQuantity(plan.procurement.suggested_quantity)} ${unit}`
          : 'None'}
      </Fact>
      <Fact label="Procurement arrival">{procurementArrival(plan)}</Fact>
    </dl>
  );
}

function PlanTransfers({ plan, unit }: { plan: StrategyPlan; unit: string }) {
  return (
    <div>
      <h5 className="text-xs font-semibold uppercase tracking-wide text-ink-muted">Transfers</h5>
      <ul className="mt-1 space-y-0.5 text-sm">
        {plan.transfers.map((transfer) => (
          <li key={transfer.donor.id}>
            {transfer.donor.name}:{' '}
            <span className="tabular">{formatQuantity(transfer.quantity)}</span> {unit}, arrives{' '}
            {formatDate(transfer.estimated_arrival_date)}
          </li>
        ))}
      </ul>
    </div>
  );
}

function PlanCard({
  plan,
  unit,
  recommended,
}: {
  plan: StrategyPlan;
  unit: string;
  recommended: boolean;
}) {
  return (
    <li
      className={`rounded-[var(--radius-card)] border bg-surface p-4 shadow-sm ${
        recommended ? 'border-2 border-primary' : 'border-line'
      }`}
      data-recommended={recommended}
    >
      <article aria-label={`Plan ${planLetter(plan)}: ${plan.label}`} className="space-y-3">
        <div className="space-y-1.5">
          <h4 className="text-sm font-semibold">
            Plan {planLetter(plan)} — {plan.label}
          </h4>
          <PlanBadges plan={plan} recommended={recommended} />
        </div>
        <PlanFacts plan={plan} unit={unit} />
        {plan.procurement?.supplier ? (
          <p className="text-xs text-ink-muted">Supplier: {plan.procurement.supplier.name}</p>
        ) : null}
        {plan.transfers.length > 0 ? <PlanTransfers plan={plan} unit={unit} /> : null}
        {plan.reason_codes.length > 0 ? (
          <ul className="list-disc space-y-0.5 pl-5 text-sm">
            {plan.reason_codes.map((code) => (
              <li key={code}>{reasonText(code)}</li>
            ))}
          </ul>
        ) : null}
      </article>
    </li>
  );
}

/** "Compare strategies" panel: read-only POST to /redistribution/optimise. */
export function StrategyComparison({
  recipientFacilityId,
  medicineId,
  horizonDays,
  unit,
}: {
  recipientFacilityId: string;
  medicineId: string;
  horizonDays: number | '';
  unit: string;
}) {
  const mutation = useCompareStrategies();
  const result = mutation.data;

  return (
    <section aria-label="Compare strategies" className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-base font-semibold">Compare strategies</h2>
        <button
          type="button"
          disabled={mutation.isPending}
          onClick={() =>
            mutation.mutate({
              recipient_facility_id: recipientFacilityId,
              medicine_id: medicineId,
              ...(horizonDays === '' ? {} : { horizon_days: horizonDays }),
            })
          }
          className="rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-white hover:bg-primary-ink disabled:opacity-60"
        >
          {result ? 'Refresh comparison' : 'Compare strategies'}
        </button>
      </div>
      <p className="text-sm text-ink-muted">
        Four plans (A–D) evaluated by a deterministic baseline. Read-only: nothing is proposed,
        reserved or shipped.
      </p>
      {mutation.isPending ? <LoadingState label="Comparing strategies…" variant="panel" /> : null}
      {mutation.isError ? (
        <ErrorState
          error={mutation.error}
          onRetry={() =>
            mutation.mutate({
              recipient_facility_id: recipientFacilityId,
              medicine_id: medicineId,
              ...(horizonDays === '' ? {} : { horizon_days: horizonDays }),
            })
          }
        />
      ) : null}
      {result && !mutation.isPending ? (
        <div className="space-y-3">
          {result.recommended_plan_code === null ? (
            <Callout tone="warning" title="No recommended plan">
              No plan is feasible for this recipient and medicine, so none is recommended.
            </Callout>
          ) : null}
          <ul className="grid gap-3 lg:grid-cols-2">
            {result.plans.map((plan) => (
              <PlanCard
                key={plan.code}
                plan={plan}
                unit={unit}
                recommended={plan.code === result.recommended_plan_code}
              />
            ))}
          </ul>
          <p className="text-xs text-ink-muted">
            Solver: {result.solver.type.replace(/_/g, ' ')} ({result.solver.status}) · algorithm{' '}
            {result.meta.algorithm_version}. The recommendation is a ranking by this baseline, not a
            proof of optimality.
          </p>
        </div>
      ) : null}
    </section>
  );
}
