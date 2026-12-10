/**
 * Pure presentation helpers for the Digital Twin (no React, no three.js).
 *
 * The backend sends a schematic normalised layout (x, y in [0, 1], north up). These helpers map it
 * into scene units, relax sites apart so building plots never overlap (the layout is schematic,
 * not a map), and derive display-only health states from backend counts. No business rule is
 * recomputed here: health is the worst stockout risk level the API reported for the facility.
 */
import type { FacilityType, RiskCounts, TransferStatus } from '../../types/api';
import type { NetworkEdge, NetworkNode, NetworkTransfer } from './types';

/** Scene extent (world units) the normalised layout is spread over. */
export const WORLD_SIZE = 340;
/** Minimum centre-to-centre distance between two facility sites after relaxation. */
export const MIN_SITE_DISTANCE = 78;

export type HealthLevel = 'critical' | 'high' | 'medium' | 'low' | 'unknown' | 'closed';

export interface SitePosition {
  id: string;
  /** World x (east). */
  x: number;
  /** World z (south). Three.js is y-up, so north is negative z. */
  z: number;
}

/** Worst reported stockout risk; closed/inactive facilities are shown as closed. */
export function facilityHealth(node: Pick<NetworkNode, 'facility' | 'risk_counts'>): HealthLevel {
  if (node.facility.status !== 'active') return 'closed';
  const order: (keyof RiskCounts)[] = ['critical', 'high', 'medium', 'low', 'unknown'];
  const counts = node.risk_counts;
  for (const level of order) {
    if (counts[level] > 0) return level;
  }
  return 'unknown';
}

export const HEALTH_LABEL: Record<HealthLevel, string> = {
  critical: 'Critical stockout risk',
  high: 'High stockout risk',
  medium: 'Medium stockout risk',
  low: 'Low risk',
  unknown: 'Risk unknown (insufficient data)',
  closed: 'Temporarily closed / inactive',
};

/** Restrained risk palette (design tokens) — always paired with a text label in the UI. */
export const HEALTH_COLOR: Record<HealthLevel, string> = {
  critical: '#b54747',
  high: '#c0703a',
  medium: '#b7913a',
  low: '#2f765f',
  unknown: '#7a8a94',
  closed: '#5b6770',
};

export const FACILITY_TYPE_LABEL: Record<FacilityType, string> = {
  regional_hospital: 'Regional hospital',
  district_hospital: 'District hospital',
  community_health_centre: 'Community health centre',
  primary_clinic: 'Primary clinic',
  central_store: 'Central medical store',
};

/** Approximate plot radius per facility type (used for spacing, rings and labels). */
export const SITE_RADIUS: Record<FacilityType, number> = {
  regional_hospital: 34,
  district_hospital: 27,
  community_health_centre: 21,
  primary_clinic: 16,
  central_store: 28,
};

type Point = { id: string; x: number; z: number };

/** Pushes a pair apart symmetrically if closer than `required`; returns whether it moved. */
function separatePair(a: Point, b: Point, pairIndex: number, required: number): boolean {
  let dx = b.x - a.x;
  let dz = b.z - a.z;
  let dist = Math.hypot(dx, dz);
  if (dist >= required) return false;
  if (dist < 1e-6) {
    // Coincident points: separate along a stable direction derived from the indices.
    dx = Math.cos(pairIndex);
    dz = Math.sin(pairIndex);
    dist = 1;
  }
  const push = (required - dist) / 2 + 0.01;
  const ux = dx / dist;
  const uz = dz / dist;
  a.x -= ux * push;
  a.z -= uz * push;
  b.x += ux * push;
  b.z += uz * push;
  return true;
}

function recentre(points: Point[]): void {
  if (!points.length) return;
  const cx = points.reduce((s, p) => s + p.x, 0) / points.length;
  const cz = points.reduce((s, p) => s + p.z, 0) / points.length;
  for (const p of points) {
    p.x -= cx;
    p.z -= cz;
  }
}

/**
 * Normalised layout -> world positions, then a deterministic relaxation so no two sites are
 * closer than `minDistance`. Relative orientation is preserved; the result is re-centred.
 */
export function layoutSites(
  nodes: readonly Pick<NetworkNode, 'facility' | 'layout'>[],
  {
    size = WORLD_SIZE,
    minDistance = MIN_SITE_DISTANCE,
    iterations = 200,
    minDistanceFor,
  }: {
    size?: number;
    minDistance?: number;
    iterations?: number;
    /** Per-pair minimum (overrides `minDistance`), e.g. scaled by both plot sizes. */
    minDistanceFor?: (i: number, j: number) => number;
  } = {},
): SitePosition[] {
  const points: Point[] = nodes.map((n) => ({
    id: n.facility.id,
    x: (n.layout.x - 0.5) * size,
    z: (n.layout.y - 0.5) * size,
  }));
  const required = minDistanceFor ?? (() => minDistance);
  for (let iter = 0; iter < iterations; iter += 1) {
    let moved = false;
    points.forEach((a, i) => {
      points.slice(i + 1).forEach((b, offset) => {
        const j = i + 1 + offset;
        moved = separatePair(a, b, i + j, required(i, j)) || moved;
      });
    });
    if (!moved) break;
  }
  recentre(points);
  return points;
}

/** 3D twin world extent: wider than the 2D schematic so every facility gets its own campus. */
export const TWIN_WORLD_SIZE = 600;

/**
 * Centre-to-centre distance two campuses need: both plots, their landscaping belts and open
 * ground between them (roughly twice the former fixed 78-unit spacing for the larger sites).
 */
export function campusSpacing(a: FacilityType, b: FacilityType): number {
  return (SITE_RADIUS[a] + SITE_RADIUS[b]) * 1.8 + 44;
}

/** Deterministic 3D campus layout (the 2D map keeps `layoutSites` defaults). */
export function layoutCampuses(
  nodes: readonly Pick<NetworkNode, 'facility' | 'layout'>[],
): SitePosition[] {
  return layoutSites(nodes, {
    size: TWIN_WORLD_SIZE,
    iterations: 400,
    minDistanceFor: (i, j) =>
      campusSpacing(
        nodes[i]?.facility.facility_type ?? 'primary_clinic',
        nodes[j]?.facility.facility_type ?? 'primary_clinic',
      ),
  });
}

export interface RoadSegment {
  key: string;
  aId: string;
  bId: string;
  /** Both directed routes of the pair. */
  routes: NetworkEdge[];
  /** At least one direction is available. */
  available: boolean;
  coldChain: boolean;
  transitDays: number;
}

/** Collapse directed routes into undirected road segments (one road per facility pair). */
export function roadSegments(edges: readonly NetworkEdge[]): RoadSegment[] {
  const byPair = new Map<string, { aId: string; bId: string; routes: NetworkEdge[] }>();
  for (const edge of edges) {
    const forward = edge.from_facility_id < edge.to_facility_id;
    const aId = forward ? edge.from_facility_id : edge.to_facility_id;
    const bId = forward ? edge.to_facility_id : edge.from_facility_id;
    const key = `${aId}|${bId}`;
    const entry = byPair.get(key) ?? { aId, bId, routes: [] };
    entry.routes.push(edge);
    byPair.set(key, entry);
  }
  return [...byPair.entries()]
    .map(([key, { aId, bId, routes }]) => ({
      key,
      aId,
      bId,
      routes,
      available: routes.some((r) => r.status === 'available'),
      coldChain: routes.every((r) => r.cold_chain_capable),
      transitDays: Math.min(...routes.map((r) => r.transit_days)),
    }))
    .sort((a, b) => a.key.localeCompare(b.key));
}

/** Gentle, deterministic bend so roads read as roads rather than ruler lines. */
export function roadControlPoint(
  a: { x: number; z: number },
  b: { x: number; z: number },
  bend = 0.12,
): { x: number; z: number } {
  const mx = (a.x + b.x) / 2;
  const mz = (a.z + b.z) / 2;
  const dx = b.x - a.x;
  const dz = b.z - a.z;
  // Perpendicular offset; sign fixed by orientation so the result is order-independent.
  const sign = a.x + a.z < b.x + b.z ? 1 : -1;
  return { x: mx - dz * bend * sign, z: mz + dx * bend * sign };
}

/** Point on a quadratic Bézier at t in [0, 1]. */
export function quadraticPoint(
  p0: { x: number; z: number },
  c: { x: number; z: number },
  p1: { x: number; z: number },
  t: number,
): { x: number; z: number } {
  const u = 1 - t;
  return {
    x: u * u * p0.x + 2 * u * t * c.x + t * t * p1.x,
    z: u * u * p0.z + 2 * u * t * c.z + t * t * p1.z,
  };
}

export type TransferVisual = 'proposed' | 'approved' | 'in_transit';

export function transferVisual(status: TransferStatus): TransferVisual | null {
  if (status === 'proposed') return 'proposed';
  if (status === 'approved') return 'approved';
  if (status === 'dispatched_simulated') return 'in_transit';
  return null;
}

export const TRANSFER_LABEL: Record<TransferVisual, string> = {
  proposed: 'Proposed transfer (awaiting simulated approval)',
  approved: 'Approved transfer (awaiting simulated dispatch)',
  in_transit: 'In transit (simulated dispatch)',
};

export const TRANSFER_COLOR: Record<TransferVisual, string> = {
  proposed: '#b7913a',
  approved: '#397d7a',
  in_transit: '#2d6b86',
};

/** Transfers touching a facility, split by direction. */
export function transfersFor(
  facilityId: string,
  transfers: readonly NetworkTransfer[],
): { inbound: NetworkTransfer[]; outbound: NetworkTransfer[] } {
  return {
    inbound: transfers.filter((t) => t.recipient_facility_id === facilityId),
    outbound: transfers.filter((t) => t.donor_facility_id === facilityId),
  };
}

/** Small deterministic PRNG (mulberry32) for repeatable scene dressing. */
export function seededRandom(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Stable numeric hash of a string (FNV-1a), for per-facility deterministic variation. */
export function hashString(value: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < value.length; i += 1) {
    h ^= value.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return h >>> 0;
}

export interface RoadLink {
  key: string;
  aId: string;
  bId: string;
  length: number;
}

/**
 * Physical road network for the 3D scene: the relative neighbourhood graph of the sites (an edge
 * a-b exists when no third site is closer to both). It is connected, sparse and has no crossing
 * shortcuts, so it reads like a real regional road system. Logistics routes from the API are
 * then shown travelling along it (see `shortestPath`).
 */
export function roadNetwork(sites: readonly SitePosition[]): RoadLink[] {
  const d = (a: SitePosition, b: SitePosition) => Math.hypot(a.x - b.x, a.z - b.z);
  const links: RoadLink[] = [];
  for (let i = 0; i < sites.length; i += 1) {
    for (let j = i + 1; j < sites.length; j += 1) {
      const a = sites[i];
      const b = sites[j];
      if (!a || !b) continue;
      const ab = d(a, b);
      const blocked = sites.some((c) => c !== a && c !== b && Math.max(d(a, c), d(b, c)) < ab);
      if (blocked) continue;
      const [aId, bId] = a.id < b.id ? [a.id, b.id] : [b.id, a.id];
      links.push({ key: `${aId}|${bId}`, aId, bId, length: ab });
    }
  }
  return links.sort((x, y) => x.key.localeCompare(y.key));
}

type Adjacency = Map<string, { id: string; w: number }[]>;

function adjacency(links: readonly RoadLink[]): Adjacency {
  const adj: Adjacency = new Map();
  for (const l of links) {
    adj.set(l.aId, [...(adj.get(l.aId) ?? []), { id: l.bId, w: l.length }]);
    adj.set(l.bId, [...(adj.get(l.bId) ?? []), { id: l.aId, w: l.length }]);
  }
  return adj;
}

/** The open node with the smallest known distance; the first one inserted wins a tie. */
function nearestOpen(open: ReadonlySet<string>, dist: ReadonlyMap<string, number>): string | null {
  let current: string | null = null;
  for (const id of open) {
    if (current === null || (dist.get(id) ?? Infinity) < (dist.get(current) ?? Infinity)) {
      current = id;
    }
  }
  return current;
}

/** Walks `prev` back from `to`; null if the chain is broken. */
function tracePath(prev: ReadonlyMap<string, string>, from: string, to: string): string[] | null {
  const path = [to];
  while (path[0] !== from) {
    const p = prev.get(path[0] ?? '');
    if (!p) return null;
    path.unshift(p);
  }
  return path;
}

/** Dijkstra over the road network; returns the site ids along the path (inclusive) or null. */
export function shortestPath(
  links: readonly RoadLink[],
  from: string,
  to: string,
): string[] | null {
  if (from === to) return [from];
  const adj = adjacency(links);
  const dist = new Map<string, number>([[from, 0]]);
  const prev = new Map<string, string>();
  const open = new Set<string>([from]);
  for (let current = nearestOpen(open, dist); current !== null; current = nearestOpen(open, dist)) {
    open.delete(current);
    if (current === to) break;
    const base = dist.get(current) ?? Infinity;
    for (const { id, w } of adj.get(current) ?? []) {
      if (base + w < (dist.get(id) ?? Infinity)) {
        dist.set(id, base + w);
        prev.set(id, current);
        open.add(id);
      }
    }
  }
  return dist.has(to) ? tracePath(prev, from, to) : null;
}
