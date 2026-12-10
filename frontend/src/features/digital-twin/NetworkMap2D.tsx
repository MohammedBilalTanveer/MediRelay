/**
 * 2D schematic network map — the WebGL fallback and an always-available alternative view.
 * Same data and same layout as the 3D scene; every facility is a keyboard-operable button.
 */
import { useMemo, type KeyboardEvent } from 'react';

import {
  FACILITY_TYPE_LABEL,
  facilityHealth,
  HEALTH_COLOR,
  HEALTH_LABEL,
  layoutSites,
  quadraticPoint,
  roadControlPoint,
  roadSegments,
  TRANSFER_COLOR,
  TRANSFER_LABEL,
  transferVisual,
} from './layout';
import type { NetworkOverview } from './types';

interface Props {
  data: NetworkOverview;
  selectedId: string | null;
  onSelect: (id: string | null) => void;
}

const VIEW = 1000;
const PAD = 90;

export function NetworkMap2D({ data, selectedId, onSelect }: Props) {
  const sites = useMemo(() => layoutSites(data.nodes), [data.nodes]);
  const roads = useMemo(() => roadSegments(data.edges), [data.edges]);
  const project = useMemo(() => {
    const xs = sites.map((s) => s.x);
    const zs = sites.map((s) => s.z);
    const minX = Math.min(...xs);
    const minZ = Math.min(...zs);
    const span = Math.max(Math.max(...xs) - minX, Math.max(...zs) - minZ, 1);
    const scale = (VIEW - PAD * 2) / span;
    return (p: { x: number; z: number }) => ({
      x: PAD + (p.x - minX) * scale,
      y: PAD + (p.z - minZ) * scale,
    });
  }, [sites]);
  const pos = useMemo(() => new Map(sites.map((s) => [s.id, project(s)])), [sites, project]);

  const curve = (aId: string, bId: string) => {
    const a = pos.get(aId);
    const b = pos.get(bId);
    if (!a || !b) return null;
    const c = roadControlPoint({ x: a.x, z: a.y }, { x: b.x, z: b.y });
    return { a, b, c: { x: c.x, y: c.z } };
  };

  const onKey = (e: KeyboardEvent<SVGGElement>, id: string) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      onSelect(id);
    }
  };

  return (
    <svg
      viewBox={`0 0 ${VIEW} ${VIEW}`}
      className="h-full w-full"
      role="group"
      aria-label="Schematic 2D map of facilities, routes and active transfers"
    >
      <defs>
        {(['proposed', 'approved', 'in_transit'] as const).map((v) => (
          <marker
            key={v}
            id={`arrow-${v}`}
            viewBox="0 0 10 10"
            refX="8"
            refY="5"
            markerWidth="6"
            markerHeight="6"
            orient="auto-start-reverse"
          >
            <path d="M0,0 L10,5 L0,10 z" fill={TRANSFER_COLOR[v]} />
          </marker>
        ))}
      </defs>
      <rect width={VIEW} height={VIEW} fill="#e9eef0" />
      {roads.map((r) => {
        const k = curve(r.aId, r.bId);
        if (!k) return null;
        return (
          <path
            key={r.key}
            d={`M${k.a.x},${k.a.y} Q${k.c.x},${k.c.y} ${k.b.x},${k.b.y}`}
            fill="none"
            stroke={r.available ? '#9aa6ad' : '#b54747'}
            strokeWidth={r.available ? 5 : 3}
            strokeDasharray={r.available ? undefined : '10 8'}
            opacity={r.available ? 0.7 : 0.8}
          >
            <title>{`Route, ${r.transitDays} day(s) transit${r.available ? '' : ', unavailable'}`}</title>
          </path>
        );
      })}
      {data.transfers.map((t, i) => {
        const visual = transferVisual(t.status);
        const k = curve(t.donor_facility_id, t.recipient_facility_id);
        if (!visual || !k) return null;
        const a = { x: k.a.x, z: k.a.y };
        const b = { x: k.b.x, z: k.b.y };
        const c = { x: k.c.x, z: k.c.y };
        const mid = quadraticPoint(a, c, b, 0.5);
        return (
          <g key={t.transfer_id}>
            <path
              d={`M${k.a.x},${k.a.y} Q${k.c.x},${k.c.y} ${k.b.x},${k.b.y}`}
              fill="none"
              stroke={TRANSFER_COLOR[visual]}
              strokeWidth={6}
              strokeDasharray={visual === 'proposed' ? '14 10' : undefined}
              markerEnd={`url(#arrow-${visual})`}
              transform={`translate(0 ${(i % 2) * 6 - 3})`}
            >
              <title>{`${t.proposal_code}: ${TRANSFER_LABEL[visual]}, ${t.quantity} ${t.medicine.base_unit} ${t.medicine.name}`}</title>
            </path>
            <circle cx={mid.x} cy={mid.z} r={3} fill={TRANSFER_COLOR[visual]} />
          </g>
        );
      })}
      {data.nodes.map((node) => {
        const p = pos.get(node.facility.id);
        if (!p) return null;
        const health = facilityHealth(node);
        const selected = node.facility.id === selectedId;
        return (
          <g
            key={node.facility.id}
            transform={`translate(${p.x} ${p.y})`}
            role="button"
            tabIndex={0}
            aria-pressed={selected}
            // Starts with the visible code and health (WCAG 2.5.3 Label in Name), then adds context.
            aria-label={`${node.facility.code} ${HEALTH_LABEL[health]} — ${node.facility.name}, ${FACILITY_TYPE_LABEL[node.facility.facility_type]}`}
            onClick={() => onSelect(node.facility.id)}
            onKeyDown={(e) => onKey(e, node.facility.id)}
            className="cursor-pointer focus:outline-none [&:focus-visible>circle.focus]:opacity-100"
          >
            <circle
              className="focus"
              r={40}
              fill="none"
              stroke="#2d6b86"
              strokeWidth={4}
              opacity={0}
            />
            {selected ? <circle r={34} fill="none" stroke="#172b3a" strokeWidth={4} /> : null}
            <circle r={26} fill="#f8fafb" stroke={HEALTH_COLOR[health]} strokeWidth={7} />
            <text
              aria-hidden="true"
              textAnchor="middle"
              dy="0.35em"
              fontSize={13}
              fontWeight={600}
              fill="#1f2d36"
            >
              {node.facility.code.split('-').pop()}
            </text>
            <text textAnchor="middle" y={50} fontSize={18} fontWeight={600} fill="#1f2d36">
              {node.facility.code}
            </text>
            <text textAnchor="middle" y={70} fontSize={14} fill="#62727d">
              {HEALTH_LABEL[health]}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
