import { describe, expect, it } from 'vitest';

import type { FacilityRef, FacilityType, RiskCounts } from '../../types/api';
import {
  campusSpacing,
  facilityHealth,
  hashString,
  layoutCampuses,
  layoutSites,
  quadraticPoint,
  roadControlPoint,
  roadSegments,
  seededRandom,
  transferVisual,
  transfersFor,
} from './layout';
import type { NetworkEdge, NetworkTransfer } from './types';

const zero: RiskCounts = { critical: 0, high: 0, medium: 0, low: 0, unknown: 0 };

function facility(id: string, status: FacilityRef['status'] = 'active'): FacilityRef {
  return { id, code: id, name: id, facility_type: 'district_hospital', status };
}

function edge(from: string, to: string, extra: Partial<NetworkEdge> = {}): NetworkEdge {
  return {
    route_id: `${from}>${to}`,
    from_facility_id: from,
    to_facility_id: to,
    transit_days: 1,
    distance_km: 10,
    cold_chain_capable: true,
    status: 'available',
    is_synthetic: true,
    ...extra,
  };
}

describe('facilityHealth', () => {
  it('returns the worst reported level', () => {
    expect(
      facilityHealth({ facility: facility('a'), risk_counts: { ...zero, low: 3, high: 1 } }),
    ).toBe('high');
    expect(
      facilityHealth({ facility: facility('a'), risk_counts: { ...zero, critical: 1, low: 9 } }),
    ).toBe('critical');
    expect(facilityHealth({ facility: facility('a'), risk_counts: zero })).toBe('unknown');
  });

  it('shows closed facilities as closed regardless of counts', () => {
    expect(
      facilityHealth({
        facility: facility('a', 'temporarily_closed'),
        risk_counts: { ...zero, critical: 2 },
      }),
    ).toBe('closed');
  });
});

describe('layoutSites', () => {
  it('keeps every pair at least the minimum distance apart and re-centres', () => {
    const nodes = [
      { facility: facility('a'), layout: { x: 0.5, y: 0.5 } },
      { facility: facility('b'), layout: { x: 0.52, y: 0.5 } },
      { facility: facility('c'), layout: { x: 0.5, y: 0.5 } },
      { facility: facility('d'), layout: { x: 1, y: 0 } },
    ];
    const sites = layoutSites(nodes, { minDistance: 60 });
    for (const [i, si] of sites.entries()) {
      for (const sj of sites.slice(i + 1)) {
        const d = Math.hypot(si.x - sj.x, si.z - sj.z);
        expect(d).toBeGreaterThanOrEqual(59.9);
      }
    }
    const cx = sites.reduce((s, p) => s + p.x, 0) / sites.length;
    expect(Math.abs(cx)).toBeLessThan(1e-9);
  });

  it('is deterministic and preserves east/west orientation of distant sites', () => {
    const nodes = [
      { facility: facility('w'), layout: { x: 0, y: 0.5 } },
      { facility: facility('e'), layout: { x: 1, y: 0.5 } },
    ];
    const first = layoutSites(nodes);
    expect(layoutSites(nodes)).toEqual(first);
    expect(first[0]?.x).toBeLessThan(first[1]?.x ?? Number.NaN);
  });
});

describe('layoutCampuses', () => {
  it('gives every campus pair the size-aware spacing, deterministically', () => {
    const typed = (id: string, type: FacilityType, x: number, y: number) => ({
      facility: { ...facility(id), facility_type: type },
      layout: { x, y },
    });
    const nodes = [
      typed('rh', 'regional_hospital', 0.589, 0.473),
      typed('cms', 'central_store', 0.538, 0.437),
      typed('chc', 'community_health_centre', 0.818, 0.509),
      typed('dh', 'district_hospital', 0.92, 0.42),
    ];
    const sites = layoutCampuses(nodes);
    for (const [i, si] of sites.entries()) {
      for (const [k, sj] of sites.slice(i + 1).entries()) {
        const j = i + 1 + k;
        const need = campusSpacing(
          nodes[i]!.facility.facility_type,
          nodes[j]!.facility.facility_type,
        );
        expect(Math.hypot(si.x - sj.x, si.z - sj.z)).toBeGreaterThanOrEqual(need - 0.1);
      }
    }
    expect(layoutCampuses(nodes)).toEqual(sites);
    // Regional hospital and central store were 21 units apart in the old layout.
    expect(campusSpacing('regional_hospital', 'central_store')).toBeGreaterThan(150);
  });
});

describe('roads', () => {
  it('collapses directed routes into one road per pair', () => {
    const roads = roadSegments([
      edge('a', 'b'),
      edge('b', 'a', { status: 'unavailable', transit_days: 2 }),
      edge('a', 'c', { status: 'unavailable', cold_chain_capable: false }),
      edge('c', 'a', { status: 'unavailable' }),
    ]);
    expect(roads).toHaveLength(2);
    const ab = roads.find((r) => r.key === 'a|b');
    expect(ab?.available).toBe(true);
    expect(ab?.transitDays).toBe(1);
    const ac = roads.find((r) => r.key === 'a|c');
    expect(ac?.available).toBe(false);
    expect(ac?.coldChain).toBe(false);
  });

  it('bends roads symmetrically regardless of direction', () => {
    const a = { x: 0, z: 0 };
    const b = { x: 100, z: 0 };
    expect(roadControlPoint(a, b)).toEqual(roadControlPoint(b, a));
    expect(quadraticPoint(a, roadControlPoint(a, b), b, 0)).toEqual(a);
    expect(quadraticPoint(a, roadControlPoint(a, b), b, 1)).toEqual(b);
  });
});

describe('transfers', () => {
  const t = (status: NetworkTransfer['status'], donor: string, recipient: string) =>
    ({
      transfer_id: `${donor}-${recipient}-${status}`,
      proposal_code: 'TP-1',
      donor_facility_id: donor,
      recipient_facility_id: recipient,
      status,
      quantity: 10,
      medicine: {} as NetworkTransfer['medicine'],
    }) satisfies NetworkTransfer;

  it('maps active statuses to visuals and hides terminal ones', () => {
    expect(transferVisual('proposed')).toBe('proposed');
    expect(transferVisual('approved')).toBe('approved');
    expect(transferVisual('dispatched_simulated')).toBe('in_transit');
    expect(transferVisual('received_simulated')).toBeNull();
    expect(transferVisual('rejected')).toBeNull();
  });

  it('splits transfers by direction', () => {
    const all = [t('proposed', 'a', 'b'), t('approved', 'b', 'c')];
    const forB = transfersFor('b', all);
    expect(forB.inbound).toHaveLength(1);
    expect(forB.outbound).toHaveLength(1);
  });
});

describe('deterministic helpers', () => {
  it('seededRandom repeats for the same seed and stays in [0, 1)', () => {
    const a = seededRandom(hashString('NV-RH01'));
    const b = seededRandom(hashString('NV-RH01'));
    const values = Array.from({ length: 50 }, () => a());
    expect(values).toEqual(Array.from({ length: 50 }, () => b()));
    expect(values.every((v) => v >= 0 && v < 1)).toBe(true);
  });
});

describe('road network', () => {
  const site = (id: string, x: number, z: number) => ({ id, x, z });
  it('connects neighbours without long shortcuts and routes along it', async () => {
    const { roadNetwork, shortestPath } = await import('./layout');
    // Four sites on a line: only consecutive pairs get roads.
    const sites = [site('a', 0, 0), site('b', 100, 0), site('c', 200, 5), site('d', 300, 0)];
    const links = roadNetwork(sites);
    expect(links.map((l) => l.key)).toEqual(['a|b', 'b|c', 'c|d']);
    expect(shortestPath(links, 'a', 'd')).toEqual(['a', 'b', 'c', 'd']);
    expect(shortestPath(links, 'd', 'a')).toEqual(['d', 'c', 'b', 'a']);
    expect(shortestPath(links, 'a', 'a')).toEqual(['a']);
    expect(shortestPath([], 'a', 'b')).toBeNull();
  });
});
