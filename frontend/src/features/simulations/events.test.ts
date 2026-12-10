import { describe, expect, it } from 'vitest';

import { checkScenario, newDraft, toScenarioEvent } from './events';

describe('toScenarioEvent', () => {
  it('builds a demand surge within 1.1–5.0', () => {
    const draft = { ...newDraft(1), facility_id: 'f1', medicine_id: 'm1', multiplier: '2.5' };
    expect(toScenarioEvent(draft)).toEqual({
      event: { type: 'demand_surge', facility_id: 'f1', medicine_id: 'm1', multiplier: 2.5 },
      error: null,
    });
  });

  it.each(['1.0', '5.1', 'abc', ''])('rejects multiplier %s', (multiplier) => {
    const draft = { ...newDraft(1), facility_id: 'f1', medicine_id: 'm1', multiplier };
    expect(toScenarioEvent(draft).error).toMatch(/between 1.1 and 5.0/);
  });

  it('requires a facility and medicine for a surge', () => {
    expect(toScenarioEvent(newDraft(1)).error).toMatch(/facility and a medicine/);
  });

  it('validates supplier delay days as a whole number 1–90', () => {
    const base = { ...newDraft(1, 'supplier_delay'), shipment_id: 's1' };
    expect(toScenarioEvent({ ...base, delay_days: '10' }).event).toEqual({
      type: 'supplier_delay',
      shipment_id: 's1',
      delay_days: 10,
    });
    expect(toScenarioEvent({ ...base, delay_days: '0' }).error).toMatch(/1 and 90/);
    expect(toScenarioEvent({ ...base, delay_days: '2.5' }).error).toMatch(/1 and 90/);
    expect(toScenarioEvent({ ...newDraft(1, 'supplier_delay') }).error).toMatch(/shipment/);
  });

  it('builds route disruptions with and without extra days', () => {
    const base = { ...newDraft(1, 'route_disruption'), route_id: 'r1' };
    expect(toScenarioEvent(base).event).toEqual({
      type: 'route_disruption',
      route_id: 'r1',
      mode: 'unavailable',
    });
    expect(toScenarioEvent({ ...base, route_mode: 'delay', extra_days: '4' }).event).toEqual({
      type: 'route_disruption',
      route_id: 'r1',
      mode: 'delay',
      extra_days: 4,
    });
    expect(toScenarioEvent({ ...base, route_mode: 'delay', extra_days: '31' }).error).toMatch(
      /1–30/,
    );
  });

  it('builds outage and recall events', () => {
    expect(toScenarioEvent({ ...newDraft(1, 'facility_outage'), facility_id: 'f1' }).event).toEqual(
      { type: 'facility_outage', facility_id: 'f1' },
    );
    expect(toScenarioEvent({ ...newDraft(1, 'batch_recall'), batch_id: 'b1' }).event).toEqual({
      type: 'batch_recall',
      batch_id: 'b1',
    });
    expect(toScenarioEvent(newDraft(1, 'batch_recall')).error).toMatch(/batch/);
  });
});

describe('checkScenario', () => {
  const valid = { ...newDraft(1), facility_id: 'f', medicine_id: 'm' };

  it('accepts a named scenario with a valid horizon and valid events', () => {
    const check = checkScenario('  Outbreak  ', '30', [valid]);
    expect(check).toMatchObject({ name: 'Outbreak', horizonDays: 30, valid: true });
    expect(check.nameError).toBeNull();
    expect(check.horizonError).toBeNull();
    expect(check.events).toHaveLength(1);
  });

  it.each([
    ['ab', '30', 'Name must be 3–120 characters.', null],
    ['x'.repeat(121), '30', 'Name must be 3–120 characters.', null],
    ['Outbreak', '6', null, 'Horizon must be 7–90 days.'],
    ['Outbreak', '91', null, 'Horizon must be 7–90 days.'],
    ['Outbreak', '7.5', null, 'Horizon must be 7–90 days.'],
    ['Outbreak', '', null, 'Horizon must be 7–90 days.'],
  ])('rejects name %j with horizon %j', (name, horizon, nameError, horizonError) => {
    const check = checkScenario(name, horizon, [valid]);
    expect(check.nameError).toBe(nameError);
    expect(check.horizonError).toBe(horizonError);
    expect(check.valid).toBe(false);
  });

  it('is invalid while any event is incomplete, and reports which one', () => {
    const check = checkScenario('Outbreak', '30', [valid, newDraft(2, 'batch_recall')]);
    expect(check.valid).toBe(false);
    expect(check.events).toHaveLength(1);
    expect(check.results[1]?.error).toBe('Choose a batch.');
  });
});
