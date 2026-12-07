import type { ScenarioEvent, ScenarioEventType } from '../../types/api';

/** Editable form state for one scenario event; converted to the API shape by `toScenarioEvent`. */
export interface EventDraft {
  key: number;
  type: ScenarioEventType;
  facility_id: string;
  medicine_id: string;
  shipment_id: string;
  batch_id: string;
  route_id: string;
  multiplier: string;
  delay_days: string;
  route_mode: 'unavailable' | 'delay';
  extra_days: string;
}

export const EVENT_LABEL: Record<ScenarioEventType, string> = {
  demand_surge: 'Demand surge',
  supplier_delay: 'Supplier delay',
  facility_outage: 'Facility outage',
  batch_recall: 'Batch recall',
  route_disruption: 'Route disruption',
};

export const EVENT_HINT: Record<ScenarioEventType, string> = {
  demand_surge: 'Multiply daily consumption of one medicine at one facility (1.1–5.0×).',
  supplier_delay: 'Push an open supplier shipment back by 1–90 days.',
  facility_outage:
    'Temporarily close a facility: its routes become unavailable; its own demand continues.',
  batch_recall: 'Recall one batch: it becomes unusable and untransferable in the scenario.',
  route_disruption: 'Make one transport route unavailable, or add 1–30 days of transit.',
};

export const MAX_EVENTS = 5;

export function newDraft(key: number, type: ScenarioEventType = 'demand_surge'): EventDraft {
  return {
    key,
    type,
    facility_id: '',
    medicine_id: '',
    shipment_id: '',
    batch_id: '',
    route_id: '',
    multiplier: '1.5',
    delay_days: '14',
    route_mode: 'unavailable',
    extra_days: '3',
  };
}

function intInRange(raw: string, min: number, max: number): number | null {
  if (!/^\d+$/.test(raw.trim())) return null;
  const value = Number(raw);
  return value >= min && value <= max ? value : null;
}

function decimalInRange(raw: string, min: number, max: number): number | null {
  if (!/^\d+(\.\d+)?$/.test(raw.trim())) return null;
  const value = Number(raw);
  return value >= min && value <= max ? value : null;
}

/** Client-side validation mirrors the contract bounds; the backend revalidates everything. */
export function toScenarioEvent(
  draft: EventDraft,
): { event: ScenarioEvent; error: null } | { event: null; error: string } {
  const fail = (error: string) => ({ event: null, error }) as const;
  switch (draft.type) {
    case 'demand_surge': {
      if (!draft.facility_id || !draft.medicine_id)
        return fail('Choose a facility and a medicine.');
      const multiplier = decimalInRange(draft.multiplier, 1.1, 5);
      if (multiplier === null) return fail('Multiplier must be between 1.1 and 5.0.');
      return {
        event: {
          type: 'demand_surge',
          facility_id: draft.facility_id,
          medicine_id: draft.medicine_id,
          multiplier,
        },
        error: null,
      };
    }
    case 'supplier_delay': {
      if (!draft.shipment_id) return fail('Choose an open supplier shipment.');
      const delay = intInRange(draft.delay_days, 1, 90);
      if (delay === null) return fail('Delay must be a whole number of days between 1 and 90.');
      return {
        event: { type: 'supplier_delay', shipment_id: draft.shipment_id, delay_days: delay },
        error: null,
      };
    }
    case 'facility_outage':
      if (!draft.facility_id) return fail('Choose a facility.');
      return { event: { type: 'facility_outage', facility_id: draft.facility_id }, error: null };
    case 'batch_recall':
      if (!draft.batch_id) return fail('Choose a batch.');
      return { event: { type: 'batch_recall', batch_id: draft.batch_id }, error: null };
    case 'route_disruption': {
      if (!draft.route_id) return fail('Choose a route.');
      if (draft.route_mode === 'unavailable') {
        return {
          event: { type: 'route_disruption', route_id: draft.route_id, mode: 'unavailable' },
          error: null,
        };
      }
      const extra = intInRange(draft.extra_days, 1, 30);
      if (extra === null) return fail('Extra transit must be a whole number of days, 1–30.');
      return {
        event: {
          type: 'route_disruption',
          route_id: draft.route_id,
          mode: 'delay',
          extra_days: extra,
        },
        error: null,
      };
    }
  }
}
