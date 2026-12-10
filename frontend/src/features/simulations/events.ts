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

type Conversion = { event: ScenarioEvent; error: null } | { event: null; error: string };

const fail = (error: string): Conversion => ({ event: null, error });
const ok = (event: ScenarioEvent): Conversion => ({ event, error: null });

function demandSurge(draft: EventDraft): Conversion {
  if (!draft.facility_id || !draft.medicine_id) return fail('Choose a facility and a medicine.');
  const multiplier = decimalInRange(draft.multiplier, 1.1, 5);
  if (multiplier === null) return fail('Multiplier must be between 1.1 and 5.0.');
  return ok({
    type: 'demand_surge',
    facility_id: draft.facility_id,
    medicine_id: draft.medicine_id,
    multiplier,
  });
}

function supplierDelay(draft: EventDraft): Conversion {
  if (!draft.shipment_id) return fail('Choose an open supplier shipment.');
  const delay = intInRange(draft.delay_days, 1, 90);
  if (delay === null) return fail('Delay must be a whole number of days between 1 and 90.');
  return ok({ type: 'supplier_delay', shipment_id: draft.shipment_id, delay_days: delay });
}

function facilityOutage(draft: EventDraft): Conversion {
  if (!draft.facility_id) return fail('Choose a facility.');
  return ok({ type: 'facility_outage', facility_id: draft.facility_id });
}

function batchRecall(draft: EventDraft): Conversion {
  if (!draft.batch_id) return fail('Choose a batch.');
  return ok({ type: 'batch_recall', batch_id: draft.batch_id });
}

function routeDisruption(draft: EventDraft): Conversion {
  if (!draft.route_id) return fail('Choose a route.');
  if (draft.route_mode === 'unavailable') {
    return ok({ type: 'route_disruption', route_id: draft.route_id, mode: 'unavailable' });
  }
  const extra = intInRange(draft.extra_days, 1, 30);
  if (extra === null) return fail('Extra transit must be a whole number of days, 1–30.');
  return ok({
    type: 'route_disruption',
    route_id: draft.route_id,
    mode: 'delay',
    extra_days: extra,
  });
}

const CONVERTERS: Record<ScenarioEventType, (draft: EventDraft) => Conversion> = {
  demand_surge: demandSurge,
  supplier_delay: supplierDelay,
  facility_outage: facilityOutage,
  batch_recall: batchRecall,
  route_disruption: routeDisruption,
};

/** Client-side validation mirrors the contract bounds; the backend revalidates everything. */
export function toScenarioEvent(draft: EventDraft): Conversion {
  return CONVERTERS[draft.type](draft);
}

export const NAME_MIN = 3;
export const NAME_MAX = 120;
export const HORIZON_MIN = 7;
export const HORIZON_MAX = 90;

export interface ScenarioCheck {
  name: string;
  nameError: string | null;
  horizonDays: number;
  horizonError: string | null;
  /** One conversion per draft, in order. */
  results: ReturnType<typeof toScenarioEvent>[];
  events: ScenarioEvent[];
  valid: boolean;
}

/** Client-side checks for the whole scenario form; the backend revalidates everything. */
export function checkScenario(name: string, horizon: string, drafts: EventDraft[]): ScenarioCheck {
  const trimmed = name.trim();
  const nameError =
    trimmed.length < NAME_MIN || trimmed.length > NAME_MAX
      ? `Name must be ${NAME_MIN}–${NAME_MAX} characters.`
      : null;
  const horizonDays = /^\d+$/.test(horizon) ? Number(horizon) : NaN;
  const horizonError =
    Number.isInteger(horizonDays) && horizonDays >= HORIZON_MIN && horizonDays <= HORIZON_MAX
      ? null
      : `Horizon must be ${HORIZON_MIN}–${HORIZON_MAX} days.`;
  const results = drafts.map(toScenarioEvent);
  const events = results.flatMap((r) => (r.event ? [r.event] : []));
  return {
    name: trimmed,
    nameError,
    horizonDays,
    horizonError,
    results,
    events,
    valid: !nameError && !horizonError && events.length === drafts.length,
  };
}
