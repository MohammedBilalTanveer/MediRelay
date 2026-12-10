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

type Random = () => number;
type Lake = LandscapePlan['lake'];

/** Clearance tests against facility plots and roads, each with a caller-chosen margin. */
interface Clearance {
  ofSites(x: number, z: number, margin: number): boolean;
  ofRoads(x: number, z: number, margin: number): boolean;
}

/** Lake: beyond the north-west-most site, pushed away from the network centre. */
function planLake(sites: Obstacle[], clear: Clearance): Lake {
  const nw = [...sites].sort((a, b) => a.x + a.z - (b.x + b.z))[0];
  if (!nw) return null;
  const len = Math.hypot(nw.x, nw.z) || 1;
  const r = 46;
  for (let push = nw.r + r + 12; push < nw.r + r + 160; push += 6) {
    const x = nw.x + ((nw.x / len) * 0.8 - 0.35) * push;
    const z = nw.z + ((nw.z / len) * 0.8 - 0.25) * push;
    if (clear.ofSites(x, z, r + 8) && clear.ofRoads(x, z, r + 6)) return { x, z, r };
  }
  return null;
}

function planHills(rand: Random, extent: number): LandscapePlan['hills'] {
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
  return hills;
}

const MAX_FIELDS = 24;

function planFields(
  rand: Random,
  extent: number,
  lake: Lake,
  clear: Clearance,
): LandscapePlan['fields'] {
  const fields: LandscapePlan['fields'] = [];
  for (let attempt = 0; attempt < 600 && fields.length < MAX_FIELDS; attempt += 1) {
    const x = (rand() * 2 - 1) * extent * 1.1;
    const z = (rand() * 2 - 1) * extent * 1.1;
    const w = 40 + rand() * 50;
    const d = 30 + rand() * 40;
    const reach = Math.hypot(w, d) / 2;
    const blocked =
      (lake !== null && Math.hypot(x - lake.x, z - lake.z) < lake.r + reach) ||
      fields.some((f) => Math.hypot(f.x - x, f.z - z) < reach + 30) ||
      !clear.ofSites(x, z, reach + 12) ||
      !clear.ofRoads(x, z, reach * 0.6);
    if (blocked) continue;
    fields.push({ x, z, w, d, rot: rand() * Math.PI, tex: Math.floor(rand() * 4) });
  }
  return fields;
}

type Trees = LandscapePlan['trees'];

function addTree(trees: Trees, rand: Random, x: number, z: number, scale: number): void {
  trees.push({ x, z, s: scale, kind: rand() < 0.3 ? 1 : 0, tone: rand() });
}

/** Landscaping belts around each plot, leaving the entrance side (+z) open. */
function plantSiteBelts(trees: Trees, rand: Random, sites: Obstacle[], clear: Clearance): void {
  for (const site of sites) {
    const count = Math.round(site.r * 0.9);
    for (let i = 0; i < count; i += 1) {
      const angle = (i / count) * Math.PI * 2 + rand() * 0.25;
      if (Math.sin(angle) > 0.55) continue; // parking and the approach are on +z
      const dist = site.r + 5 + rand() * 7;
      const x = site.x + Math.cos(angle) * dist;
      const z = site.z + Math.sin(angle) * dist;
      if (clear.ofRoads(x, z, 3)) addTree(trees, rand, x, z, 0.8 + rand() * 0.5);
    }
  }
}

/**
 * Woodland clusters and hedgerow trees in open country. Density scales with the world area so
 * wider campus spacing does not leave bare country.
 */
function plantWoodland(
  trees: Trees,
  rand: Random,
  extent: number,
  lake: Lake,
  fields: LandscapePlan['fields'],
  clear: Clearance,
): void {
  const clusters = Math.min(72, Math.round(34 * (extent / 260) ** 2));
  for (let cluster = 0; cluster < clusters; cluster += 1) {
    const cx = (rand() * 2 - 1) * extent * 1.25;
    const cz = (rand() * 2 - 1) * extent * 1.25;
    const n = 6 + Math.floor(rand() * 14);
    for (let i = 0; i < n; i += 1) {
      const x = cx + (rand() - 0.5) * 46;
      const z = cz + (rand() - 0.5) * 46;
      const blocked =
        (lake !== null && Math.hypot(x - lake.x, z - lake.z) < lake.r + 6) ||
        fields.some((f) => Math.abs(x - f.x) < f.w / 2 + 2 && Math.abs(z - f.z) < f.d / 2 + 2) ||
        !clear.ofSites(x, z, 10) ||
        !clear.ofRoads(x, z, 4);
      if (!blocked) addTree(trees, rand, x, z, 0.9 + rand() * 0.8);
    }
  }
}

/**
 * Deterministic landscape layout around the given facility plots and roads. Features are planned
 * in a fixed order (lake, hills, fields, belts, woodland) because they share one random sequence.
 */
export function planLandscape(
  sites: Obstacle[],
  roads: Polyline[],
  extent: number,
  seed = 2026,
): LandscapePlan {
  const rand = seededRandom(seed);
  const clear: Clearance = {
    ofSites: (x, z, margin) => sites.every((s) => Math.hypot(x - s.x, z - s.z) > s.r + margin),
    ofRoads: (x, z, margin) => roads.every((r) => distToPolyline(x, z, r) > r.halfWidth + margin),
  };
  const lake = planLake(sites, clear);
  const hills = planHills(rand, extent);
  const fields = planFields(rand, extent, lake, clear);
  const trees: Trees = [];
  plantSiteBelts(trees, rand, sites, clear);
  plantWoodland(trees, rand, extent, lake, fields, clear);
  return { trees, fields, lake, hills };
}
