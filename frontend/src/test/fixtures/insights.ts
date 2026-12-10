/** Shared references, fetch stub and list fixtures for the insights and strategy comparison tests. */
import { vi } from 'vitest';
import { asFacilitySummary, asMedicine, jsonResponse } from '../render';
import type { AnalyticsMeta, AnomalyRow, FacilityRef, MedicineRef } from '../../types/api';

export const FACILITY: FacilityRef = {
  id: 'f1',
  code: 'FAC-001',
  name: 'Northgate District Hospital',
  facility_type: 'district_hospital',
  status: 'active',
};
export const FACILITY_2: FacilityRef = {
  ...FACILITY,
  id: 'f2',
  code: 'FAC-002',
  name: 'Southside Clinic',
};
export const MEDICINE: MedicineRef = {
  id: 'm1',
  code: 'MED-1',
  name: 'Amoxicillin',
  strength: '500 mg',
  dosage_form: 'capsule',
  route: 'oral',
  base_unit: 'capsule',
  storage_requirement: 'room_temperature',
};
export const META: AnalyticsMeta = {
  as_of: '2026-12-07',
  algorithm_version: 'v1',
  policy: {},
  assumptions: ['Robust z uses the median absolute deviation.'],
  limitations: ['Synthetic data only.'],
  warnings: [],
  reason_codes: [],
};

export function page<T>(items: T[], extra: Record<string, unknown> = {}) {
  return { items, total: items.length, page: 1, page_size: 25, meta: META, ...extra };
}

export type Handler = unknown | ((url: string, init?: RequestInit) => unknown);

export function stubApi(handlers: Record<string, Handler>) {
  const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    for (const [prefix, body] of Object.entries(handlers)) {
      if (url.startsWith(prefix)) {
        const value = typeof body === 'function' ? body(url, init) : body;
        return Promise.resolve(jsonResponse(value));
      }
    }
    return Promise.resolve(
      jsonResponse({ error: { code: 'NOT_FOUND', message: 'x', details: {} } }, 404),
    );
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

export function urls(mock: ReturnType<typeof stubApi>): string[] {
  return mock.mock.calls.map((call) => String(call[0]));
}

export const LISTS = {
  '/api/v1/facilities': {
    items: [asFacilitySummary(FACILITY), asFacilitySummary(FACILITY_2)],
    total: 2,
    page: 1,
    page_size: 100,
  },
  '/api/v1/medicines': {
    items: [asMedicine(MEDICINE)],
    total: 1,
    page: 1,
    page_size: 100,
  },
};

export const ANOMALY: AnomalyRow = {
  facility: FACILITY,
  medicine: MEDICINE,
  date: '2026-12-01',
  observed_quantity: 90,
  baseline_median: 30,
  mad: 4,
  robust_z: 10.12,
  deviation_abs: 60,
  deviation_pct: 200,
  window_days: 28,
  projected_stockout_date: '2026-12-15',
  projected_stockout_date_without_anomalies: null,
  reason_codes: [],
};
