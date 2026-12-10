import { describe, expect, it } from 'vitest';

import {
  cumulative,
  LANE_CLEARANCE,
  offsetPolyline,
  pathPolyline,
  pointAt,
  ribbonGeometry,
  trimmedCurve,
  type SiteCircle,
  type XZ,
} from './geometry';
import { planLandscape, type Obstacle, type Polyline } from './landscapePlan';

const SITES: Obstacle[] = [
  { x: -120, z: -90, r: 30 },
  { x: 140, z: -60, r: 26 },
  { x: 20, z: 130, r: 34 },
];
const ROADS: Polyline[] = [
  {
    points: [
      { x: -120, z: -90 },
      { x: 140, z: -60 },
    ],
    halfWidth: 5,
  },
  {
    points: [
      { x: 140, z: -60 },
      { x: 20, z: 130 },
    ],
    halfWidth: 5,
  },
];

function distanceToSegment(p: XZ, a: XZ, b: XZ): number {
  const dx = b.x - a.x;
  const dz = b.z - a.z;
  const t = Math.max(0, Math.min(1, ((p.x - a.x) * dx + (p.z - a.z) * dz) / (dx * dx + dz * dz)));
  return Math.hypot(p.x - (a.x + t * dx), p.z - (a.z + t * dz));
}

function distanceToRoad(p: XZ, road: Polyline): number {
  return Math.min(
    ...road.points.slice(1).map((b, i) => distanceToSegment(p, road.points[i] ?? b, b)),
  );
}

describe('planLandscape', () => {
  const plan = planLandscape(SITES, ROADS, 260);

  it('is deterministic for a seed and changes with the seed', () => {
    expect(planLandscape(SITES, ROADS, 260)).toEqual(plan);
    expect(planLandscape(SITES, ROADS, 260, 7).trees).not.toEqual(plan.trees);
  });

  it('keeps trees off facility plots and roads', () => {
    expect(plan.trees.length).toBeGreaterThan(0);
    for (const tree of plan.trees) {
      for (const site of SITES) {
        expect(Math.hypot(tree.x - site.x, tree.z - site.z)).toBeGreaterThan(site.r);
      }
      for (const road of ROADS) {
        expect(distanceToRoad(tree, road)).toBeGreaterThan(road.halfWidth + 3);
      }
    }
  });

  it('places at most 24 non-overlapping fields clear of plots and the lake', () => {
    expect(plan.fields.length).toBeGreaterThan(0);
    expect(plan.fields.length).toBeLessThanOrEqual(24);
    plan.fields.forEach((field, i) => {
      const reach = Math.hypot(field.w, field.d) / 2;
      for (const site of SITES) {
        expect(Math.hypot(field.x - site.x, field.z - site.z)).toBeGreaterThan(site.r + reach);
      }
      if (plan.lake) {
        expect(Math.hypot(field.x - plan.lake.x, field.z - plan.lake.z)).toBeGreaterThanOrEqual(
          plan.lake.r + reach,
        );
      }
      for (const other of plan.fields.slice(i + 1)) {
        expect(Math.hypot(field.x - other.x, field.z - other.z)).toBeGreaterThanOrEqual(reach);
      }
    });
  });

  it('puts the lake clear of every plot, and omits it when there are no plots', () => {
    expect(plan.lake).not.toBeNull();
    for (const site of SITES) {
      const lake = plan.lake as NonNullable<typeof plan.lake>;
      expect(Math.hypot(lake.x - site.x, lake.z - site.z)).toBeGreaterThan(site.r + lake.r);
    }
    expect(planLandscape([], [], 260).lake).toBeNull();
    expect(plan.hills).toHaveLength(9);
  });
});

describe('road and lane geometry', () => {
  const a: SiteCircle = { id: 'a', x: 0, z: 0, r: 20 };
  const b: SiteCircle = { id: 'b', x: 200, z: 0, r: 20 };
  const c: SiteCircle = { id: 'c', x: 200, z: 200, r: 20 };

  it('measures arc length monotonically and interpolates along it', () => {
    const line = [
      { x: 0, z: 0 },
      { x: 3, z: 4 },
      { x: 3, z: 10 },
    ];
    const lengths = cumulative(line);
    expect(lengths).toEqual([0, 5, 11]);
    expect(pointAt(line, lengths, 0).p).toEqual({ x: 0, z: 0 });
    expect(pointAt(line, lengths, 1).p).toEqual({ x: 3, z: 10 });
    const middle = pointAt(line, lengths, 5 / 11);
    expect(middle.p.x).toBeCloseTo(3);
    expect(middle.p.z).toBeCloseTo(4);
  });

  it('trims a road curve to start and end outside the given radii', () => {
    const curve = trimmedCurve(a, b, 30, 40);
    expect(curve.length).toBeGreaterThan(2);
    for (const p of curve) {
      expect(Math.hypot(p.x - a.x, p.z - a.z)).toBeGreaterThanOrEqual(30);
      expect(Math.hypot(p.x - b.x, p.z - b.z)).toBeGreaterThanOrEqual(40);
    }
  });

  it('routes a lane round intermediate plots at the lane clearance', () => {
    const lane = pathPolyline([a, b, c]);
    const clearance = b.r * LANE_CLEARANCE;
    for (const p of lane) {
      expect(Math.hypot(p.x - b.x, p.z - b.z)).toBeGreaterThanOrEqual(clearance - 1e-6);
    }
    const first = lane[0] as XZ;
    const last = lane[lane.length - 1] as XZ;
    expect(Math.hypot(first.x - a.x, first.z - a.z)).toBeLessThan(a.r * LANE_CLEARANCE + 5);
    expect(Math.hypot(last.x - c.x, last.z - c.z)).toBeLessThan(c.r * LANE_CLEARANCE + 5);
  });

  it('offsets a polyline perpendicular to its direction', () => {
    const line = [
      { x: 0, z: 0 },
      { x: 10, z: 0 },
    ];
    expect(offsetPolyline(line, 0)).toBe(line);
    expect(offsetPolyline(line, 2)).toEqual([
      { x: 0, z: 2 },
      { x: 10, z: 2 },
    ]);
  });

  it('builds a ribbon with two vertices per point and two triangles per segment', () => {
    const geometry = ribbonGeometry(
      [
        { x: 0, z: 0 },
        { x: 10, z: 0 },
        { x: 20, z: 0 },
      ],
      4,
    );
    expect(geometry.getAttribute('position').count).toBe(6);
    expect(geometry.getIndex()?.count).toBe(12);
    geometry.dispose();
  });
});
