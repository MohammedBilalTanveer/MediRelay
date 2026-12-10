import { ArrowRight } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router';

import { MetaNotes } from '../../components/common/Callout';
import { ConfirmDialog, SuccessMessage } from '../../components/common/ConfirmDialog';
import {
  Card,
  DataTable,
  linkClass,
  tdClass,
  tdNumClass,
  thClass,
  thNumClass,
} from '../../components/common/DataTable';
import { ErrorState, LoadingState } from '../../components/common/QueryState';
import { RiskBadge } from '../../components/common/RiskBadge';
import { ActionButton } from '../../components/common/workflowUi';
import { useCreateScenarioProposal, useSimulationComparison } from '../../lib/api/simulations';
import { formatDate, formatQuantity } from '../../lib/format';
import { useDemoActions } from '../../lib/workflow';
import type {
  ScenarioChangedPair,
  ScenarioComparison,
  ScenarioRecommendedAction,
  TransferDetail,
} from '../../types/api';
import { RiskShiftChart } from './RiskShiftChart';
import { medicineLabel } from '../../components/common/labels';

function Delta({ before, after, unit }: { before: number; after: number; unit?: string }) {
  const diff = after - before;
  const sign = diff > 0 ? '+' : diff < 0 ? '−' : '±';
  const tone = diff > 0 ? 'text-critical-ink' : diff < 0 ? 'text-success-ink' : 'text-ink-muted';
  return (
    <span className="tabular whitespace-nowrap">
      {formatQuantity(before)} → {formatQuantity(after)}
      {unit ? ` ${unit}` : ''}{' '}
      <span className={`text-xs font-medium ${tone}`}>
        ({sign}
        {formatQuantity(Math.abs(diff))})
      </span>
    </span>
  );
}

function dateOrDash(value: string | null): string {
  return value ? formatDate(value) : '—';
}

function coverText(value: number | null): string {
  return value === null ? '—' : `${value.toFixed(1)} d`;
}

function ActionText({ action }: { action: ScenarioRecommendedAction }) {
  if (action.type === 'redistribution') {
    return (
      <span>
        Transfer {action.quantity !== null ? formatQuantity(action.quantity) : '—'} from{' '}
        {action.donor?.code ?? '—'}
      </span>
    );
  }
  if (action.type === 'procurement') {
    return (
      <span>Procure {action.quantity !== null ? formatQuantity(action.quantity) : '—'} units</span>
    );
  }
  return <span className="text-ink-muted">No action</span>;
}

function SummaryCards({ comparison }: { comparison: ScenarioComparison }) {
  const s = comparison.summary;
  const cards: [string, number, string][] = [
    ['Pairs evaluated', s.pairs_evaluated, 'Facility-medicine pairs in the scenario run'],
    ['Pairs changed', s.changed_pairs, 'Risk, stockout date or action differs from baseline'],
    [
      'Newly critical or high',
      s.newly_critical_or_high,
      'Pairs that reach critical/high risk only in the scenario',
    ],
  ];
  return (
    <div className="grid gap-3 sm:grid-cols-3">
      {cards.map(([label, value, hint]) => (
        <div
          key={label}
          className="rounded-[var(--radius-card)] border border-line bg-surface p-4 shadow-sm"
        >
          <p className="text-sm font-medium text-ink-muted">{label}</p>
          <p className="tabular mt-1 text-2xl font-semibold">{value}</p>
          <p className="mt-1 text-xs text-ink-muted">{hint}</p>
        </div>
      ))}
    </div>
  );
}

function ChangedPairsTable({
  pairs,
  onPropose,
  proposeDisabledReason,
}: {
  pairs: ScenarioChangedPair[];
  onPropose: (pair: ScenarioChangedPair) => void;
  proposeDisabledReason: string | null;
}) {
  if (pairs.length === 0) {
    return (
      <p className="p-4 text-sm text-ink-muted">
        No facility-medicine pair changed risk, stockout date or recommended action.
      </p>
    );
  }
  return (
    <DataTable caption="Changed facility-medicine pairs, in API order" tall>
      <thead>
        <tr>
          <th scope="col" className={thClass}>
            Facility · medicine
          </th>
          <th scope="col" className={thClass}>
            Risk
          </th>
          <th scope="col" className={thClass}>
            Stockout date · cover
          </th>
          <th scope="col" className={thNumClass}>
            Unmet units
          </th>
          <th scope="col" className={thClass}>
            Scenario action
          </th>
        </tr>
      </thead>
      <tbody>
        {pairs.map((p) => (
          <tr key={`${p.facility.id}-${p.medicine.id}`}>
            <td className={tdClass}>
              <Link to={`/facilities/${p.facility.id}`} className={linkClass}>
                {p.facility.code}
              </Link>
              <Link
                to={`/forecasts/${p.facility.id}/${p.medicine.id}`}
                className={`${linkClass} block text-xs`}
              >
                {medicineLabel(p.medicine)}
              </Link>
            </td>
            <td className={tdClass}>
              <span className="inline-flex flex-wrap items-center gap-1">
                <RiskBadge level={p.baseline_risk} />
                <ArrowRight aria-label="to" className="size-3.5 text-ink-muted" />
                <RiskBadge level={p.scenario_risk} />
              </span>
            </td>
            <td className={`${tdClass} tabular text-sm`}>
              <span className="block">
                {dateOrDash(p.baseline_stockout_date)} → {dateOrDash(p.scenario_stockout_date)}
              </span>
              <span className="block text-xs text-ink-muted">
                Cover {coverText(p.baseline_days_of_cover)} → {coverText(p.scenario_days_of_cover)}
              </span>
            </td>
            <td className={tdNumClass}>
              <Delta before={p.baseline_unmet_units} after={p.scenario_unmet_units} />
            </td>
            <td className={`${tdClass} text-sm`}>
              <ActionText action={p.recommended_action} />
              {p.baseline_recommended_action.type !== p.recommended_action.type ||
              p.baseline_recommended_action.donor?.id !== p.recommended_action.donor?.id ? (
                <span className="block text-xs text-ink-muted">
                  Baseline: <ActionText action={p.baseline_recommended_action} />
                </span>
              ) : null}
              {p.recommended_action.type === 'redistribution' && p.recommended_action.donor ? (
                <div className="mt-1.5">
                  <ActionButton onClick={() => onPropose(p)} disabledReason={proposeDisabledReason}>
                    Propose transfer
                  </ActionButton>
                </div>
              ) : null}
            </td>
          </tr>
        ))}
      </tbody>
    </DataTable>
  );
}

function FacilityEffects({ comparison }: { comparison: ScenarioComparison }) {
  return (
    <DataTable caption="Risk counts per facility (baseline → scenario)">
      <thead>
        <tr>
          <th scope="col" className={thClass}>
            Facility
          </th>
          <th scope="col" className={thNumClass}>
            Critical
          </th>
          <th scope="col" className={thNumClass}>
            High
          </th>
          <th scope="col" className={thNumClass}>
            Medium
          </th>
          <th scope="col" className={thNumClass}>
            Low
          </th>
          <th scope="col" className={thNumClass}>
            Unknown
          </th>
        </tr>
      </thead>
      <tbody>
        {comparison.facility_effects.map((f) => (
          <tr key={f.facility.id}>
            <th scope="row" className={`${tdClass} text-left font-medium`}>
              {f.facility.name} ({f.facility.code})
            </th>
            {(['critical', 'high', 'medium', 'low', 'unknown'] as const).map((level) => (
              <td key={level} className={tdNumClass}>
                <Delta before={f.baseline[level]} after={f.scenario[level]} />
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </DataTable>
  );
}

function PerMedicine({ comparison }: { comparison: ScenarioComparison }) {
  return (
    <DataTable caption="Per-medicine effects (units of each medicine; never summed across medicines)">
      <thead>
        <tr>
          <th scope="col" className={thClass}>
            Medicine
          </th>
          <th scope="col" className={thNumClass}>
            Unmet demand
          </th>
          <th scope="col" className={thNumClass}>
            Expiry residual
          </th>
          <th scope="col" className={thNumClass}>
            Suggested procurement
          </th>
        </tr>
      </thead>
      <tbody>
        {comparison.per_medicine.map((m) => (
          <tr key={m.medicine.id}>
            <th scope="row" className={`${tdClass} text-left font-medium`}>
              {medicineLabel(m.medicine)}
              <span className="block text-xs font-normal text-ink-muted">
                {m.medicine.base_unit}
              </span>
            </th>
            <td className={tdNumClass}>
              <Delta before={m.baseline_unmet_units} after={m.scenario_unmet_units} />
            </td>
            <td className={tdNumClass}>
              <Delta
                before={m.baseline_expiry_residual_units}
                after={m.scenario_expiry_residual_units}
              />
            </td>
            <td className={tdNumClass}>
              <Delta before={m.baseline_procurement_units} after={m.scenario_procurement_units} />
            </td>
          </tr>
        ))}
      </tbody>
    </DataTable>
  );
}

export function Comparison({ id }: { id: string }) {
  const query = useSimulationComparison(id);
  const demo = useDemoActions();
  const proposal = useCreateScenarioProposal(id);
  const [target, setTarget] = useState<ScenarioChangedPair | null>(null);
  const [created, setCreated] = useState<TransferDetail | null>(null);

  if (query.isPending) return <LoadingState label="Comparing with baseline…" variant="page" />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  const comparison = query.data;
  const donor = target?.recommended_action.donor ?? null;

  return (
    <div className="space-y-4">
      <SummaryCards comparison={comparison} />
      {created ? (
        <SuccessMessage>
          Simulated transfer proposal{' '}
          <Link to={`/transfers/${created.id}`} className={linkClass}>
            {created.proposal_code}
          </Link>{' '}
          created from live data ({formatQuantity(created.proposed_quantity)} units,{' '}
          {created.donor.code} → {created.recipient.code}). It awaits simulated review.
        </SuccessMessage>
      ) : null}
      <RiskShiftChart
        baseline={comparison.risk_counts.baseline}
        scenario={comparison.risk_counts.scenario}
      />
      <Card label="Changed pairs">
        <div className="border-b border-line px-4 py-3">
          <h2 className="text-base font-semibold">What changes</h2>
          <p className="text-sm text-ink-muted">
            Pairs whose risk, stockout date or recommended action differs from the baseline. A
            transfer proposal is always rebuilt from live data, never from scenario figures.
          </p>
        </div>
        <ChangedPairsTable
          pairs={comparison.changed_pairs}
          onPropose={(pair) => {
            proposal.reset();
            setCreated(null);
            setTarget(pair);
          }}
          proposeDisabledReason={demo.reason}
        />
      </Card>
      <Card label="Facility effects">
        <h2 className="border-b border-line px-4 py-3 text-base font-semibold">Facility effects</h2>
        <FacilityEffects comparison={comparison} />
      </Card>
      <Card label="Medicine effects">
        <h2 className="border-b border-line px-4 py-3 text-base font-semibold">Medicine effects</h2>
        <PerMedicine comparison={comparison} />
      </Card>
      <MetaNotes meta={comparison.meta} />

      <ConfirmDialog
        open={target !== null}
        title="Propose a transfer from this scenario"
        confirmLabel="Create simulated proposal"
        pending={proposal.isPending}
        error={proposal.error}
        onClose={() => setTarget(null)}
        onConfirm={() => {
          if (!target || !donor) return;
          proposal.mutate(
            {
              recipient_facility_id: target.facility.id,
              medicine_id: target.medicine.id,
              donor_facility_id: donor.id,
            },
            {
              onSuccess: (transfer) => {
                setCreated(transfer);
                setTarget(null);
              },
            },
          );
        }}
        description={
          target && donor ? (
            <div className="space-y-2">
              <p>
                <strong>{medicineLabel(target.medicine)}</strong> from <strong>{donor.name}</strong>{' '}
                to <strong>{target.facility.name}</strong>.
              </p>
              <p>
                The backend re-runs the live redistribution check for this donor and builds the
                proposal from current stock. The quantity may differ from the scenario figure, and
                the request is refused if live data no longer supports it.
              </p>
            </div>
          ) : null
        }
      />
    </div>
  );
}
