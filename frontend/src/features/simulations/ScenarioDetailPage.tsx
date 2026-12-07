import { ArrowLeft, ArrowRight } from 'lucide-react';
import { useMemo, useState } from 'react';
import { Link, useParams } from 'react-router';

import { Callout, MetaNotes } from '../../components/common/Callout';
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
import { PageHeader } from '../../components/common/PageHeader';
import { ErrorState, LoadingState } from '../../components/common/QueryState';
import { RiskBadge } from '../../components/common/RiskBadge';
import { ActionButton } from '../../components/common/workflowUi';
import { useBatch, useFacilities, useMedicines } from '../../lib/api/inventory';
import {
  useCreateScenarioProposal,
  useSimulation,
  useSimulationComparison,
} from '../../lib/api/simulations';
import { formatDate, formatQuantity } from '../../lib/format';
import { formatDateTime, useDemoActions } from '../../lib/workflow';
import type {
  ScenarioChangedPair,
  ScenarioComparison,
  ScenarioEvent,
  ScenarioRecommendedAction,
  ScenarioRun,
  TransferDetail,
} from '../../types/api';
import { useNetworkOverview } from '../digital-twin/api';
import { RiskShiftChart } from './RiskShiftChart';
import { EVENT_LABEL } from './events';
import { medicineLabel } from '../../components/common/labels';

function BatchLabel({ id }: { id: string }) {
  const batch = useBatch(id);
  if (!batch.data) return <span className="tabular">{id.slice(0, 8)}</span>;
  return (
    <span>
      batch {batch.data.batch_number} ({batch.data.medicine.name} at {batch.data.facility.code})
    </span>
  );
}

function EventList({ events }: { events: ScenarioEvent[] }) {
  const facilities = useFacilities({ page_size: 100 });
  const medicines = useMedicines({ page_size: 100 });
  const network = useNetworkOverview();
  const facility = useMemo(
    () => new Map((facilities.data?.items ?? []).map((f) => [f.id, `${f.name} (${f.code})`])),
    [facilities.data],
  );
  const medicine = useMemo(
    () => new Map((medicines.data?.items ?? []).map((m) => [m.id, `${medicineLabel(m)}`])),
    [medicines.data],
  );
  const route = useMemo(() => {
    const data = network.data;
    if (!data) return new Map<string, string>();
    const code = new Map(data.nodes.map((n) => [n.facility.id, n.facility.code]));
    return new Map(
      data.edges.map((e) => [
        e.route_id,
        `${code.get(e.from_facility_id) ?? '?'} → ${code.get(e.to_facility_id) ?? '?'}`,
      ]),
    );
  }, [network.data]);
  const name = (map: Map<string, string>, id: string) => map.get(id) ?? id.slice(0, 8);

  return (
    <ol className="space-y-2">
      {events.map((event, i) => (
        <li key={i} className="flex flex-wrap items-baseline gap-2 text-sm">
          <span className="rounded border border-line bg-surface-muted px-1.5 py-0.5 text-xs font-semibold">
            {EVENT_LABEL[event.type]}
          </span>
          <span>
            {event.type === 'demand_surge' ? (
              <>
                {name(medicine, event.medicine_id)} demand ×{event.multiplier} at{' '}
                {name(facility, event.facility_id)}
              </>
            ) : null}
            {event.type === 'supplier_delay' ? (
              <>
                Supplier shipment <span className="tabular">{event.shipment_id.slice(0, 8)}</span>{' '}
                delayed by {event.delay_days} days
              </>
            ) : null}
            {event.type === 'facility_outage' ? (
              <>{name(facility, event.facility_id)} temporarily closed; its routes unavailable</>
            ) : null}
            {event.type === 'batch_recall' ? (
              <>
                Recall of <BatchLabel id={event.batch_id} />
              </>
            ) : null}
            {event.type === 'route_disruption' ? (
              <>
                Route {name(route, event.route_id)}{' '}
                {event.mode === 'unavailable'
                  ? 'unavailable'
                  : `+${event.extra_days ?? 0} days transit`}
              </>
            ) : null}
          </span>
        </li>
      ))}
    </ol>
  );
}

function RunFacts({ run }: { run: ScenarioRun }) {
  const facts: [string, string][] = [
    ['Business date (as of)', formatDate(run.as_of)],
    ['Horizon', `${run.horizon_days} days`],
    ['Run at', formatDateTime(run.created_at)],
    ['Algorithm', run.algorithm_version],
    ['Snapshot fingerprint', run.snapshot_sha256.slice(0, 12)],
  ];
  return (
    <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 lg:grid-cols-5">
      {facts.map(([label, value]) => (
        <div key={label}>
          <dt className="text-xs font-medium uppercase tracking-wide text-ink-muted">{label}</dt>
          <dd className="tabular font-medium">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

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

function Comparison({ id }: { id: string }) {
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

export function ScenarioDetailPage() {
  const { scenarioId = '' } = useParams();
  const run = useSimulation(scenarioId);

  return (
    <div className="space-y-4">
      <Link to="/simulations" className={`${linkClass} inline-flex items-center gap-1 text-sm`}>
        <ArrowLeft aria-hidden="true" className="size-4" />
        Crisis Lab
      </Link>
      {run.isPending ? (
        <LoadingState label="Loading scenario…" variant="page" />
      ) : run.isError ? (
        <ErrorState error={run.error} onRetry={() => void run.refetch()} />
      ) : (
        <>
          <PageHeader
            title={run.data.name}
            description="Scenario compared with the live baseline."
          />
          <Callout tone="warning" title={run.data.simulation_label}>
            This is a hypothetical scenario on an isolated snapshot. Live inventory, transfers and
            procurement are unchanged.
          </Callout>
          <Card label="Scenario">
            <div className="space-y-4 p-4">
              <RunFacts run={run.data} />
              <div>
                <h2 className="mb-2 text-sm font-semibold">Events</h2>
                <EventList events={run.data.events} />
              </div>
            </div>
          </Card>
          <Comparison id={scenarioId} />
        </>
      )}
    </div>
  );
}
