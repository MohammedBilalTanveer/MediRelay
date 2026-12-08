/**
 * Deterministic landscape planning (lake, hills, fields, trees) kept clear of plots and roads.
 */
import { seededRandom } from '../layout';

export interface Obstacle {
  x: number;
  z: number;
  r: number;
}

export interface Polyline {
  points: { x: number; z: number }[];
  halfWidth: number;
}

export interface LandscapePlan {
  trees: { x: number; z: number; s: number; kind: 0 | 1; tone: number }[];
  fields: { x: number; z: number; w: number; d: number; rot: number; tex: number }[];
  lake: { x: number; z: number; r: number } | null;
  hills: { x: number; z: number; r: number; h: number }[];
}

function distToPolyline(x: number, z: number, line: Polyline): number {
  let best = Infinity;
  const pts = line.points;
  for (let i = 0; i < pts.length - 1; i += 1) {
    const a = pts[i];
    const b = pts[i + 1];
    if (!a || !b) continue;
    const dx = b.x - a.x;
    const dz = b.z - a.z;
    const len2 = dx * dx + dz * dz || 1;
    const t = Math.max(0, Math.min(1, ((x - a.x) * dx + (z - a.z) * dz) / len2));
    best = Math.min(best, Math.hypot(x - (a.x + t * dx), z - (a.z + t * dz)));
  }
  return best;
}

/** Deterministic landscape layout around the given facility plots and roads. */
export function planLandscape(
  sites: Obstacle[],
  roads: Polyline[],
  extent: number,
  seed = 2026,
): LandscapePlan {
  const rand = seededRandom(seed);
  const clearOfRoads = (x: number, z: number, margin: number) =>
    roads.every((r) => distToPolyline(x, z, r) > r.halfWidth + margin);
  const clearOfSites = (x: number, z: number, margin: number) =>
    sites.every((s) => Math.hypot(x - s.x, z - s.z) > s.r + margin);

  // Lake: beyond the north-west-most site, pushed away from the network centre.
  let lake: LandscapePlan['lake'] = null;
  const nw = [...sites].sort((a, b) => a.x + a.z - (b.x + b.z))[0];
  if (nw) {
    const len = Math.hypot(nw.x, nw.z) || 1;
    const r = 46;
    for (let push = nw.r + r + 12; push < nw.r + r + 160; push += 6) {
      const x = nw.x + ((nw.x / len) * 0.8 - 0.35) * push;
      const z = nw.z + ((nw.z / len) * 0.8 - 0.25) * push;
      if (clearOfSites(x, z, r + 8) && clearOfRoads(x, z, r + 6)) {
        lake = { x, z, r };
        break;
      }
    }
  }

  const hills: LandscapePlan['hills'] = [];
  for (let i = 0; i < 9; i += 1) {
    const angle = (i / 9) * Math.PI * 2 + rand() * 0.4;
    const dist = extent * (2 + rand() * 0.6);
    hills.push({
      x: Math.cos(angle) * dist,
      z: Math.sin(angle) * dist,
      r: 150 + rand() * 90,
      h: 12 + rand() * 12,
    });
  }

  const fields: LandscapePlan['fields'] = [];
  const maxFields = 24;
  for (let attempt = 0; attempt < 600 && fields.length < maxFields; attempt += 1) {
    const x = (rand() * 2 - 1) * extent * 1.1;
    const z = (rand() * 2 - 1) * extent * 1.1;
    const w = 40 + rand() * 50;
    const d = 30 + rand() * 40;
    const reach = Math.hypot(w, d) / 2;
    const inLake = lake ? Math.hypot(x - lake.x, z - lake.z) < lake.r + reach : false;
    const overlapsField = fields.some((f) => Math.hypot(f.x - x, f.z - z) < reach + 30);
    if (inLake || overlapsField) continue;
    if (!clearOfSites(x, z, reach + 12) || !clearOfRoads(x, z, reach * 0.6)) continue;
    fields.push({ x, z, w, d, rot: rand() * Math.PI, tex: Math.floor(rand() * 4) });
  }

  const trees: LandscapePlan['trees'] = [];
  const addTree = (x: number, z: number, scale: number) => {
    trees.push({ x, z, s: scale, kind: rand() < 0.3 ? 1 : 0, tone: rand() });
  };
  // Landscaping belts around each plot.
  for (const site of sites) {
    const count = Math.round(site.r * 0.9);
    for (let i = 0; i < count; i += 1) {
      const angle = (i / count) * Math.PI * 2 + rand() * 0.25;
      // Keep the entrance side (+z, where parking and the approach are) open.
      if (Math.sin(angle) > 0.55) continue;
      const dist = site.r + 5 + rand() * 7;
      const x = site.x + Math.cos(angle) * dist;
      const z = site.z + Math.sin(angle) * dist;
      if (clearOfRoads(x, z, 3)) addTree(x, z, 0.8 + rand() * 0.5);
    }
  }
  // Woodland clusters and hedgerow trees in open country.
  // Density scales with the world area so wider campus spacing does not leave bare country.
  const clusters = Math.min(72, Math.round(34 * (extent / 260) ** 2));
  for (let cluster = 0; cluster < clusters; cluster += 1) {
    const cx = (rand() * 2 - 1) * extent * 1.25;
    const cz = (rand() * 2 - 1) * extent * 1.25;
    const n = 6 + Math.floor(rand() * 14);
    for (let i = 0; i < n; i += 1) {
      const x = cx + (rand() - 0.5) * 46;
      const z = cz + (rand() - 0.5) * 46;
      const inLake = lake ? Math.hypot(x - lake.x, z - lake.z) < lake.r + 6 : false;
      const inField = fields.some(
        (f) => Math.abs(x - f.x) < f.w / 2 + 2 && Math.abs(z - f.z) < f.d / 2 + 2,
      );
      if (inLake || inField || !clearOfSites(x, z, 10) || !clearOfRoads(x, z, 4)) continue;
      addTree(x, z, 0.9 + rand() * 0.8);
    }
  }
  return { trees, fields, lake, hills };
}
