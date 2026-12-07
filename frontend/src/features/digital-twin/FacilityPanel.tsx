import { Link } from 'react-router';

import { labelize } from '../../components/common/labels';
import type { RiskCounts } from '../../types/api';
import {
  FACILITY_TYPE_LABEL,
  facilityHealth,
  HEALTH_COLOR,
  HEALTH_LABEL,
  TRANSFER_LABEL,
  transfersFor,
  transferVisual,
} from './layout';
import type { NetworkNode, NetworkOverview } from './types';

const RISK_ORDER: (keyof RiskCounts)[] = ['critical', 'high', 'medium', 'low', 'unknown'];

export function FacilityPanel({
  data,
  node,
  onClose,
}: {
  data: NetworkOverview;
  node: NetworkNode;
  onClose: () => void;
}) {
  const health = facilityHealth(node);
  const names = new Map(data.nodes.map((n) => [n.facility.id, n.facility]));
  const { inbound, outbound } = transfersFor(node.facility.id, data.transfers);
  const routes = data.edges
    .filter((e) => e.from_facility_id === node.facility.id)
    .map((e) => ({ edge: e, to: names.get(e.to_facility_id) }))
    .sort((a, b) => (a.to?.code ?? '').localeCompare(b.to?.code ?? ''));
  const total = RISK_ORDER.reduce((s, k) => s + node.risk_counts[k], 0);

  return (
    <section aria-labelledby="twin-panel-title" className="flex h-full flex-col">
      <header className="flex items-start justify-between gap-3 border-b border-line px-4 py-3">
        <div className="min-w-0">
          <p className="text-xs font-medium uppercase tracking-wide text-ink-muted">
            {FACILITY_TYPE_LABEL[node.facility.facility_type]} · {node.facility.code}
          </p>
          <h2 id="twin-panel-title" className="truncate text-base font-semibold text-ink">
            {node.facility.name}
          </h2>
          <p className="mt-1 flex items-center gap-1.5 text-sm text-ink">
            <span
              aria-hidden="true"
              className="inline-block h-2.5 w-2.5 rounded-full"
              style={{ backgroundColor: HEALTH_COLOR[health] }}
            />
            {HEALTH_LABEL[health]}
          </p>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="rounded-md border border-line px-2 py-1 text-xs text-ink-muted hover:bg-surface-muted"
        >
          Close
        </button>
      </header>

      <div className="flex-1 space-y-4 overflow-y-auto px-4 py-3 text-sm">
        <dl className="grid grid-cols-2 gap-x-3 gap-y-2">
          <dt className="text-ink-muted">Status</dt>
          <dd className="text-right">{labelize(node.facility.status)}</dd>
          <dt className="text-ink-muted">Cold-chain storage</dt>
          <dd className="text-right">{node.has_cold_chain_storage ? 'Yes' : 'No'}</dd>
          <dt className="text-ink-muted">Expiry-at-risk batches</dt>
          <dd className="tabular text-right">{node.expiry_at_risk_batches}</dd>
          <dt className="text-ink-muted">Medicines with surplus</dt>
          <dd className="tabular text-right">{node.surplus_medicine_count}</dd>
        </dl>

        <div>
          <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-ink-muted">
            Stockout risk by medicine ({total})
          </h3>
          <table className="w-full text-sm">
            <caption className="sr-only">Count of medicines per stockout risk level</caption>
            <tbody>
              {RISK_ORDER.map((level) => (
                <tr key={level} className="border-b border-line/60 last:border-0">
                  <th scope="row" className="py-1 text-left font-normal capitalize">
                    {level}
                  </th>
                  <td className="tabular py-1 text-right">{node.risk_counts[level]}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div>
          <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-ink-muted">
            Active transfers
          </h3>
          {inbound.length + outbound.length === 0 ? (
            <p className="text-ink-muted">No active transfers.</p>
          ) : (
            <ul className="space-y-1.5">
              {[
                ...inbound.map((t) => ({ t, dir: 'In' })),
                ...outbound.map((t) => ({ t, dir: 'Out' })),
              ].map(({ t, dir }) => {
                const visual = transferVisual(t.status);
                const other = names.get(
                  dir === 'In' ? t.donor_facility_id : t.recipient_facility_id,
                );
                return (
                  <li
                    key={t.transfer_id}
                    className="rounded-md border border-line bg-surface px-2.5 py-1.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <Link
                        to={`/transfers/${t.transfer_id}`}
                        className="font-medium text-primary-ink underline-offset-2 hover:underline"
                      >
                        {t.proposal_code}
                      </Link>
                      <span className="text-xs text-ink-muted">
                        {dir === 'In' ? 'from' : 'to'} {other?.code ?? 'unknown'}
                      </span>
                    </div>
                    <p className="text-xs text-ink-muted">
                      {t.quantity.toLocaleString()} {t.medicine.base_unit} · {t.medicine.name}
                    </p>
                    <p className="text-xs text-ink">
                      {visual ? TRANSFER_LABEL[visual] : labelize(t.status)}
                    </p>
                  </li>
                );
              })}
            </ul>
          )}
        </div>

        <div>
          <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-ink-muted">
            Outbound routes
          </h3>
          <table className="w-full text-sm">
            <caption className="sr-only">Routes from this facility</caption>
            <thead>
              <tr className="text-xs text-ink-muted">
                <th scope="col" className="py-1 text-left font-medium">
                  To
                </th>
                <th scope="col" className="py-1 text-right font-medium">
                  Transit
                </th>
                <th scope="col" className="py-1 text-right font-medium">
                  Status
                </th>
              </tr>
            </thead>
            <tbody>
              {routes.map(({ edge, to }) => (
                <tr key={edge.route_id} className="border-t border-line/60">
                  <td className="py-1">{to?.code ?? 'unknown'}</td>
                  <td className="tabular py-1 text-right">
                    {edge.transit_days} d{edge.cold_chain_capable ? ' · cold' : ''}
                  </td>
                  <td
                    className={`py-1 text-right ${edge.status === 'available' ? '' : 'font-medium text-critical-ink'}`}
                  >
                    {edge.status === 'available' ? 'Available' : 'Unavailable'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <footer className="flex flex-wrap gap-2 border-t border-line px-4 py-3">
        <Link
          to={`/facilities/${node.facility.id}`}
          className="rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-white hover:bg-sidebar-active"
        >
          Facility details
        </Link>
        <Link
          to={`/forecasts?facility_id=${node.facility.id}`}
          className="rounded-md border border-line px-3 py-1.5 text-sm font-medium text-ink hover:bg-surface-muted"
        >
          Stockout risks
        </Link>
      </footer>
    </section>
  );
}
