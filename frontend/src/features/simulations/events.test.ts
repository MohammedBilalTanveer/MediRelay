import { describe, expect, it } from 'vitest';

import { newDraft, toScenarioEvent } from './events';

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
