/**
 * Pure polyline / ribbon geometry helpers for roads and transfer lanes (XZ ground plane).
 */
import * as THREE from 'three';

import { quadraticPoint, roadControlPoint } from '../layout';

export type XZ = { x: number; z: number };

export function sampleCurve(a: XZ, b: XZ, samples = 64): XZ[] {
  const c = roadControlPoint(a, b);
  return Array.from({ length: samples + 1 }, (_, i) => quadraticPoint(a, c, b, i / samples));
}

/** Flat ribbon along a polyline. U runs along the length (in `uScale` units), V across. */
export function ribbonGeometry(
  points: XZ[],
  width: number,
  { offset = 0, uScale = 24 }: { offset?: number; uScale?: number } = {},
): THREE.BufferGeometry {
  const positions: number[] = [];
  const uvs: number[] = [];
  const indices: number[] = [];
  let travelled = 0;
  points.forEach((p, i) => {
    const prev = points[Math.max(0, i - 1)] ?? p;
    const next = points[Math.min(points.length - 1, i + 1)] ?? p;
    const tx = next.x - prev.x;
    const tz = next.z - prev.z;
    const len = Math.hypot(tx, tz) || 1;
    const nx = -tz / len;
    const nz = tx / len;
    if (i > 0) travelled += Math.hypot(p.x - prev.x, p.z - prev.z);
    const cx = p.x + nx * offset;
    const cz = p.z + nz * offset;
    positions.push(cx + (nx * width) / 2, 0, cz + (nz * width) / 2);
    positions.push(cx - (nx * width) / 2, 0, cz - (nz * width) / 2);
    const u = travelled / uScale;
    uvs.push(u, 1, u, 0);
    if (i < points.length - 1) {
      const k = i * 2;
      indices.push(k, k + 2, k + 1, k + 1, k + 2, k + 3);
    }
  });
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geometry.setIndex(indices);
  geometry.computeVertexNormals();
  return geometry;
}

/** Accurate arc-length positions along a sampled polyline. */
export function cumulative(points: XZ[]): number[] {
  const out = [0];
  for (let i = 1; i < points.length; i += 1) {
    const a = points[i - 1];
    const b = points[i];
    out.push((out[i - 1] ?? 0) + (a && b ? Math.hypot(b.x - a.x, b.z - a.z) : 0));
  }
  return out;
}

export function pointAt(points: XZ[], lengths: number[], t: number): { p: XZ; heading: number } {
  const total = lengths[lengths.length - 1] ?? 0;
  const target = t * total;
  let i = 1;
  while (i < lengths.length - 1 && (lengths[i] ?? 0) < target) i += 1;
  const a = points[i - 1] ?? { x: 0, z: 0 };
  const b = points[i] ?? a;
  const la = lengths[i - 1] ?? 0;
  const lb = lengths[i] ?? la;
  const f = lb > la ? (target - la) / (lb - la) : 0;
  return {
    p: { x: a.x + (b.x - a.x) * f, z: a.z + (b.z - a.z) * f },
    heading: Math.atan2(b.x - a.x, b.z - a.z),
  };
}

export interface SiteCircle extends XZ {
  id: string;
  r: number;
}

function dist(a: XZ, b: XZ): number {
  return Math.hypot(a.x - b.x, a.z - b.z);
}

/** Road curve between two sites, trimmed so it starts/ends at the given radii. */
export function trimmedCurve(a: SiteCircle, b: SiteCircle, ra: number, rb: number): XZ[] {
  return sampleCurve(a, b, 96).filter((p) => dist(p, a) >= ra && dist(p, b) >= rb);
}

/** Arc around a site centre from point `p` to point `q` (shortest direction). */
function arcAround(c: XZ, r: number, p: XZ, q: XZ): XZ[] {
  const a0 = Math.atan2(p.z - c.z, p.x - c.x);
  const a1 = Math.atan2(q.z - c.z, q.x - c.x);
  let delta = a1 - a0;
  if (delta > Math.PI) delta -= Math.PI * 2;
  if (delta < -Math.PI) delta += Math.PI * 2;
  const steps = Math.max(2, Math.ceil(Math.abs(delta) / 0.12));
  return Array.from({ length: steps + 1 }, (_, i) => {
    const a = a0 + (delta * i) / steps;
    return { x: c.x + Math.cos(a) * r, z: c.z + Math.sin(a) * r };
  });
}

/** Clearance (x plot radius) at which lanes skirt a facility plot. */
export const LANE_CLEARANCE = 1.24;

/**
 * Polyline along the road network for a site path: leaves the origin plot edge, follows each
 * road, skirts round intermediate plots (never through buildings) and stops at the destination.
 */
export function pathPolyline(path: SiteCircle[]): XZ[] {
  const out: XZ[] = [];
  for (let i = 0; i + 1 < path.length; i += 1) {
    const a = path[i];
    const b = path[i + 1];
    if (!a || !b) continue;
    const hop = trimmedCurve(a, b, a.r * LANE_CLEARANCE, b.r * LANE_CLEARANCE);
    const first = hop[0];
    const last = out[out.length - 1];
    if (i > 0 && last && first) {
      out.push(...arcAround(a, a.r * LANE_CLEARANCE, last, first).slice(1, -1));
    }
    out.push(...hop);
  }
  return out;
}

export function offsetPolyline(points: XZ[], offset: number): XZ[] {
  if (offset === 0) return points;
  return points.map((p, i) => {
    const prev = points[Math.max(0, i - 1)] ?? p;
    const next = points[Math.min(points.length - 1, i + 1)] ?? p;
    const tx = next.x - prev.x;
    const tz = next.z - prev.z;
    const len = Math.hypot(tx, tz) || 1;
    return { x: p.x + (-tz / len) * offset, z: p.z + (tx / len) * offset };
  });
}
