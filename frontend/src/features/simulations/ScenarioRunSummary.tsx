import { useMemo } from 'react';

import { useBatch, useFacilities, useMedicines } from '../../lib/api/inventory';
import { formatDate } from '../../lib/format';
import { formatDateTime } from '../../lib/workflow';
import type { ScenarioEvent, ScenarioRun } from '../../types/api';
import { useNetworkOverview } from '../digital-twin/api';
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

export function EventList({ events }: { events: ScenarioEvent[] }) {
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

export function RunFacts({ run }: { run: ScenarioRun }) {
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
