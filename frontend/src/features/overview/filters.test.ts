import { describe, expect, it } from 'vitest';

import { scopeFilters, scopeSummary, trendMedicineId, type OverviewFilterState } from './filters';

const base: OverviewFilterState = {
  region: '',
  facilityId: '',
  trendMedicineId: '',
  windowDays: 30,
};
const facilities = [
  { id: 'a', region: 'North' },
  { id: 'b', region: 'South' },
];

describe('scopeFilters', () => {
  it('keeps a facility that belongs to the selected region', () => {
    const filters = { ...base, region: 'North', facilityId: 'a' };
    expect(scopeFilters(filters, facilities)).toBe(filters);
  });

  it('drops a facility outside the selected region, or one that does not exist', () => {
    expect(scopeFilters({ ...base, region: 'North', facilityId: 'b' }, facilities).facilityId).toBe(
      '',
    );
    expect(scopeFilters({ ...base, facilityId: 'zzz' }, facilities).facilityId).toBe('');
  });

  it('keeps the facility while the facility list is still loading', () => {
    const filters = { ...base, facilityId: 'b' };
    expect(scopeFilters(filters, [])).toBe(filters);
  });
});

describe('trendMedicineId', () => {
  const summary = { critical_items: [{ medicine: { id: 'm-critical' } }] };
  const medicines = [{ id: 'm-first' }];

  it('prefers the explicit choice, then the top critical item, then the first medicine', () => {
    expect(trendMedicineId({ ...base, trendMedicineId: 'm-chosen' }, summary, medicines)).toBe(
      'm-chosen',
    );
    expect(trendMedicineId(base, summary, medicines)).toBe('m-critical');
    expect(trendMedicineId(base, { critical_items: [] }, medicines)).toBe('m-first');
    expect(trendMedicineId(base, { critical_items: [] }, [])).toBe('');
  });

  it('waits for the summary rather than guessing', () => {
    expect(trendMedicineId(base, undefined, medicines)).toBe('');
  });
});

describe('scopeSummary', () => {
  it('describes the scope and adds the as-of date when known', () => {
    expect(scopeSummary(base, undefined, undefined)).toBe(
      'Showing all regions · all facilities · last 30 days',
    );
    expect(scopeSummary({ ...base, region: 'North', windowDays: 7 }, 'Alpha', '7 Dec 2026')).toBe(
      'Showing North · Alpha · last 7 days · as of 7 Dec 2026',
    );
  });
});
