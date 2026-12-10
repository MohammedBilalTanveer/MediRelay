/**
 * Healthcare Network Digital Twin (Final plan §10, API_CONTRACT §3.13).
 *
 * The 3D scene is lazy-loaded (three.js never blocks other pages) and only mounted when WebGL is
 * available; the 2D schematic map is the fallback and is always selectable. A facility table
 * offers a fully accessible text alternative.
 */
import { lazy, Suspense, useEffect, useMemo, useState, type ReactNode } from 'react';
import { House, Minus, Plus, RotateCcw, RotateCw } from 'lucide-react';

import { PageHeader } from '../../components/common/PageHeader';
import { ErrorState, LoadingState } from '../../components/common/QueryState';
import { useNetworkOverview } from './api';
import type { NetworkOverview } from './types';
import { FacilityPanel } from './FacilityPanel';
import {
  FACILITY_TYPE_LABEL,
  facilityHealth,
  HEALTH_COLOR,
  HEALTH_LABEL,
  TRANSFER_COLOR,
  TRANSFER_LABEL,
  transferVisual,
  type HealthLevel,
  type TransferVisual,
} from './layout';
import { NetworkMap2D } from './NetworkMap2D';
import type { ViewCommand } from './scene/TwinScene';
import { isWebGLAvailable } from './webgl';

const TwinScene = lazy(() => import('./scene/TwinScene'));

function usePrefersReducedMotion(): boolean {
  const query = '(prefers-reduced-motion: reduce)';
  const [reduced, setReduced] = useState(
    () =>
      typeof window !== 'undefined' &&
      typeof window.matchMedia === 'function' &&
      window.matchMedia(query).matches,
  );
  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return undefined;
    const mq = window.matchMedia(query);
    const onChange = () => setReduced(mq.matches);
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);
  return reduced;
}

type ViewMode = '3d' | '2d';

function Segmented({
  value,
  onChange,
  disabled3d,
}: {
  value: ViewMode;
  onChange: (v: ViewMode) => void;
  disabled3d: boolean;
}) {
  const btn = (mode: ViewMode, label: string, disabled = false) => (
    <button
      type="button"
      aria-pressed={value === mode}
      disabled={disabled}
      onClick={() => onChange(mode)}
      className={`px-3 py-1.5 text-sm font-medium first:rounded-l-md last:rounded-r-md disabled:cursor-not-allowed disabled:opacity-50 ${
        value === mode ? 'bg-sidebar text-white' : 'bg-white text-ink hover:bg-surface-muted'
      }`}
    >
      {label}
    </button>
  );
  return (
    <div
      role="group"
      aria-label="Map view"
      className="inline-flex rounded-md border border-line shadow-sm"
    >
      {btn('3d', '3D twin', disabled3d)}
      {btn('2d', '2D map')}
    </div>
  );
}

function ControlButton({
  label,
  onClick,
  children,
}: {
  label: string;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      onClick={onClick}
      className="grid h-8 w-8 place-items-center rounded-md border border-line bg-white/95 text-ink shadow-sm hover:bg-white"
    >
      {children}
    </button>
  );
}

function Legend({
  healthCounts,
  transferCounts,
}: {
  healthCounts: Map<HealthLevel, number>;
  transferCounts: Map<TransferVisual, number>;
}) {
  const levels: HealthLevel[] = ['critical', 'high', 'medium', 'low', 'unknown', 'closed'];
  return (
    <div className="space-y-2 text-xs text-ink">
      <p className="font-semibold uppercase tracking-wide text-ink-muted">
        Facility health (worst medicine)
      </p>
      <ul className="grid grid-cols-2 gap-x-3 gap-y-1">
        {levels.map((l) => (
          <li key={l} className="flex items-center gap-1.5">
            <span
              aria-hidden="true"
              className="inline-block h-2.5 w-2.5 rounded-full"
              style={{ backgroundColor: HEALTH_COLOR[l] }}
            />
            <span>
              {HEALTH_LABEL[l]}{' '}
              <span className="tabular text-ink-muted">({healthCounts.get(l) ?? 0})</span>
            </span>
          </li>
        ))}
      </ul>
      <p className="pt-1 font-semibold uppercase tracking-wide text-ink-muted">
        Routes & transfers
      </p>
      <ul className="space-y-1">
        {(['proposed', 'approved', 'in_transit'] as const).map((v) => (
          <li key={v} className="flex items-center gap-1.5">
            <span
              aria-hidden="true"
              className="inline-block h-1.5 w-5 rounded"
              style={{ backgroundColor: TRANSFER_COLOR[v] }}
            />
            <span>
              {TRANSFER_LABEL[v]}{' '}
              <span className="tabular text-ink-muted">({transferCounts.get(v) ?? 0})</span>
            </span>
          </li>
        ))}
        <li className="flex items-center gap-1.5">
          <span
            aria-hidden="true"
            className="inline-block h-1.5 w-5 rounded border border-dashed border-critical"
          />
          <span>Route unavailable (hatched road with barriers)</span>
        </li>
      </ul>
    </div>
  );
}

function findNode(data: NetworkOverview | undefined, facilityId: string | null) {
  return data?.nodes.find((n) => n.facility.id === facilityId) ?? null;
}

export function DigitalTwinPage() {
  const query = useNetworkOverview();
  const [webgl] = useState(isWebGLAvailable);
  const reducedMotion = usePrefersReducedMotion();
  const [mode, setMode] = useState<ViewMode>(() => (webgl ? '3d' : '2d'));
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [command, setCommand] = useState<{ kind: ViewCommand; n: number } | null>(null);
  const issue = (kind: ViewCommand) => setCommand((c) => ({ kind, n: (c?.n ?? 0) + 1 }));

  const data = query.data;
  const selected = findNode(data, selectedId);
  // 3D needs WebGL; without it the 2D schematic map is the only view.
  const show3d = mode === '3d' && webgl;
  const healthCounts = useMemo(() => {
    const m = new Map<HealthLevel, number>();
    for (const n of data?.nodes ?? [])
      m.set(facilityHealth(n), (m.get(facilityHealth(n)) ?? 0) + 1);
    return m;
  }, [data]);
  const transferCounts = useMemo(() => {
    const m = new Map<TransferVisual, number>();
    for (const t of data?.transfers ?? []) {
      const v = transferVisual(t.status);
      if (v) m.set(v, (m.get(v) ?? 0) + 1);
    }
    return m;
  }, [data]);

  return (
    <div className="space-y-4">
      <PageHeader
        title="Digital Twin"
        description="Explore facility health and simulated medicine transfer routes across the regional network."
      />
      {!webgl ? (
        <p
          role="status"
          className="rounded-md border border-warning/40 bg-warning/10 px-3 py-2 text-sm text-warning-ink"
        >
          3D view unavailable: this browser has no WebGL support. Showing the 2D schematic map.
        </p>
      ) : null}

      {query.isPending ? <LoadingState label="Loading network…" /> : null}
      {query.isError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      ) : null}

      {data ? (
        <>
          <div className="grid gap-4 lg:grid-cols-[21rem_minmax(0,1fr)] xl:grid-cols-[23rem_minmax(0,1fr)]">
            <section
              aria-label={mode === '3d' ? '3D network view' : '2D network map'}
              className="relative h-[min(74vh,760px)] min-h-[420px] min-w-0 overflow-hidden rounded-[var(--radius-card)] border border-line bg-[#dfe6ea] shadow-sm lg:col-start-2 lg:row-start-1"
            >
              <div className="absolute right-3 top-3 z-10">
                <Segmented value={mode} onChange={setMode} disabled3d={!webgl} />
              </div>
              {show3d ? (
                <Suspense fallback={<LoadingState label="Loading 3D scene…" />}>
                  <TwinScene
                    data={data}
                    selectedId={selectedId}
                    onSelect={setSelectedId}
                    reducedMotion={reducedMotion}
                    command={command}
                  />
                </Suspense>
              ) : (
                <NetworkMap2D data={data} selectedId={selectedId} onSelect={setSelectedId} />
              )}
              {show3d ? (
                <div
                  className="absolute left-3 top-3 flex flex-col gap-1.5"
                  role="toolbar"
                  aria-label="3D camera controls"
                >
                  <ControlButton label="Zoom in" onClick={() => issue('zoomIn')}>
                    <Plus size={16} aria-hidden="true" />
                  </ControlButton>
                  <ControlButton label="Zoom out" onClick={() => issue('zoomOut')}>
                    <Minus size={16} aria-hidden="true" />
                  </ControlButton>
                  <ControlButton label="Rotate left" onClick={() => issue('rotateLeft')}>
                    <RotateCcw size={16} aria-hidden="true" />
                  </ControlButton>
                  <ControlButton label="Rotate right" onClick={() => issue('rotateRight')}>
                    <RotateCw size={16} aria-hidden="true" />
                  </ControlButton>
                  <ControlButton
                    label="Reset view"
                    onClick={() => {
                      setSelectedId(null);
                      issue('reset');
                    }}
                  >
                    <House size={16} aria-hidden="true" />
                  </ControlButton>
                </div>
              ) : null}
              <p className="pointer-events-none absolute bottom-2 left-3 rounded bg-white/95 px-2 py-0.5 text-[11px] text-ink-muted">
                Schematic layout — positions and landscape are illustrative, not geographic.
                Synthetic data.
              </p>
            </section>

            <aside
              aria-label="Selected facility"
              className="min-w-0 rounded-[var(--radius-card)] border border-line bg-surface shadow-sm lg:col-start-1 lg:row-start-1 lg:h-[min(74vh,760px)] lg:min-h-[420px] lg:overflow-y-auto lg:overscroll-contain"
              aria-live="polite"
            >
              {selected ? (
                <FacilityPanel data={data} node={selected} onClose={() => setSelectedId(null)} />
              ) : (
                <div className="space-y-4 p-4">
                  <div>
                    <h2 className="text-base font-semibold text-ink">Network at a glance</h2>
                    <p className="mt-1 text-sm text-ink-muted">
                      Select a facility on the map or in the table to see its risk counts, routes
                      and active transfers.
                    </p>
                  </div>
                  <Legend healthCounts={healthCounts} transferCounts={transferCounts} />
                </div>
              )}
            </aside>
          </div>

          <section
            aria-labelledby="twin-table-title"
            className="rounded-[var(--radius-card)] border border-line bg-surface shadow-sm"
          >
            <h2
              id="twin-table-title"
              className="border-b border-line px-4 py-3 text-sm font-semibold text-ink"
            >
              Facilities in the network
            </h2>
            <div className="relative overflow-x-auto overscroll-x-contain">
              <table className="w-full text-sm">
                <thead className="bg-surface-muted text-xs text-ink-muted">
                  <tr>
                    <th scope="col" className="px-4 py-2 text-left font-medium">
                      Facility
                    </th>
                    <th scope="col" className="px-3 py-2 text-left font-medium">
                      Type
                    </th>
                    <th scope="col" className="px-3 py-2 text-left font-medium">
                      Health
                    </th>
                    <th scope="col" className="px-3 py-2 text-right font-medium">
                      Critical
                    </th>
                    <th scope="col" className="px-3 py-2 text-right font-medium">
                      High
                    </th>
                    <th scope="col" className="px-3 py-2 text-right font-medium">
                      Expiry-at-risk batches
                    </th>
                    <th scope="col" className="px-3 py-2 text-right font-medium">
                      Surplus medicines
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {data.nodes.map((n) => {
                    const h = facilityHealth(n);
                    const isSel = n.facility.id === selectedId;
                    return (
                      <tr
                        key={n.facility.id}
                        className={`border-t border-line ${isSel ? 'bg-primary/5' : ''}`}
                      >
                        <th scope="row" className="px-4 py-2 text-left font-normal">
                          <button
                            type="button"
                            aria-pressed={isSel}
                            onClick={() => setSelectedId(n.facility.id)}
                            className="text-left font-medium text-primary-ink underline-offset-2 hover:underline"
                          >
                            {n.facility.name}
                          </button>
                          <span className="ml-1.5 text-xs text-ink-muted">{n.facility.code}</span>
                        </th>
                        <td className="px-3 py-2">
                          {FACILITY_TYPE_LABEL[n.facility.facility_type]}
                        </td>
                        <td className="px-3 py-2">
                          <span className="inline-flex items-center gap-1.5">
                            <span
                              aria-hidden="true"
                              className="inline-block h-2.5 w-2.5 rounded-full"
                              style={{ backgroundColor: HEALTH_COLOR[h] }}
                            />
                            {HEALTH_LABEL[h]}
                          </span>
                        </td>
                        <td className="tabular px-3 py-2 text-right">{n.risk_counts.critical}</td>
                        <td className="tabular px-3 py-2 text-right">{n.risk_counts.high}</td>
                        <td className="tabular px-3 py-2 text-right">{n.expiry_at_risk_batches}</td>
                        <td className="tabular px-3 py-2 text-right">{n.surplus_medicine_count}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <p className="border-t border-line px-4 py-2 text-xs text-ink-muted">
              As of {data.meta.as_of} · {data.edges.length} directed routes ·{' '}
              {data.transfers.length} active transfers · {data.meta.limitations.join(' ')}
            </p>
          </section>
        </>
      ) : null}
    </div>
  );
}

export default DigitalTwinPage;
