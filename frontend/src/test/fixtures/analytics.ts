/** Shared API fixtures and fetch stubs for the overview, forecast and expiry page tests. */
import { vi } from 'vitest';
import { jsonResponse } from '../render';
import type {
  AnalyticsMeta,
  ConsumptionTrend,
  DashboardSummary,
  ExpiryRiskRow,
  FacilityRef,
  FacilitySummary,
  Medicine,
  MedicineRef,
  StockoutForecastDetail,
  StockoutRiskRow,
} from '../../types/api';

export const FACILITY: FacilityRef = {
  id: 'f1',
  code: 'FAC-001',
  name: 'Northgate District Hospital',
  facility_type: 'district_hospital',
  status: 'active',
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
  assumptions: ['Demand continues at the adjusted ADC.'],
  limitations: ['Synthetic data only.'],
  warnings: [],
  reason_codes: [],
};
export const ROW: StockoutRiskRow = {
  facility: FACILITY,
  medicine: MEDICINE,
  usable_available_quantity: 120,
  adjusted_adc: 10,
  days_of_cover: 12,
  projected_stockout_date: '2026-12-19',
  days_until_stockout: 12,
  lead_time_days: 5,
  lead_time_known: true,
  risk_level: 'critical',
  data_quality_status: 'sufficient',
  reason_codes: [],
};
export const EXPIRY: ExpiryRiskRow = {
  batch_id: 'b1',
  batch_number: 'LOT-777',
  facility: FACILITY,
  medicine: MEDICINE,
  expires_on: '2027-01-15',
  days_to_expiry: 39,
  on_hand_quantity: 500,
  reserved_quantity: 100,
  available_quantity: 400,
  adjusted_adc: 2,
  projected_consumed_before_expiry: 78,
  projected_residual_at_expiry: 322,
  assessment_status: 'assessed',
  risk_level: 'high',
  recommended_action: 'find_recipient',
  data_quality_status: 'sufficient',
  reason_codes: [],
};
export const SUMMARY: DashboardSummary = {
  meta: META,
  kpis: {
    facilities_monitored: 8,
    medicines_tracked: 20,
    stockout_risk_counts: { critical: 3, high: 2, medium: 1, low: 40, unknown: 0 },
    expiry_at_risk_batches: 4,
    pending_transfer_approvals: 1,
    pending_procurement_approvals: 2,
    pending_approvals: 3,
    transfers_in_transit: 5,
    window_days: 30,
    approved_transfers_in_window: 2,
    demand_anomalies_in_window: 3,
    procurement_actions: 6,
  },
  critical_items: [ROW],
  facility_health: [
    { facility: FACILITY, risk_counts: { critical: 1, high: 0, medium: 0, low: 5, unknown: 0 } },
  ],
  upcoming_expiry: [EXPIRY],
  recent_activity: [
    {
      id: 'a1',
      actor_type: 'demo_operator',
      actor_label: 'Demo operator',
      actor_user_id: null,
      actor_role_code: null,
      scope_organization_ids: [],
      scope_facility_ids: [],
      action: 'transfer_approved',
      entity_type: 'transfer',
      entity_id: null,
      before_state: null,
      after_state: null,
      reason: null,
      created_at: '2026-12-07T09:00:00Z',
    },
  ],
};
export const DETAIL: StockoutForecastDetail = {
  meta: META,
  facility: FACILITY,
  medicine: MEDICINE,
  quantities: {
    on_hand_total: 150,
    usable_quantity: 140,
    reserved_quantity: 20,
    usable_available_quantity: 120,
    blocked_quantity: 10,
    expired_quantity: 0,
  },
  demand: {
    adc_7: 11,
    adc_30: 10,
    adc_90: 9,
    observed_days_7: 7,
    observed_days_30: 30,
    observed_days_90: 90,
    imputed_days_30: 0,
    missing_days_30: 0,
    completeness_30: 1,
    adjusted_adc: 10.3,
    method: 'weighted_30_7',
    weights: { adc_30: 0.7, adc_7: 0.3 },
  },
  history: [{ date: '2026-12-06', quantity: 10, data_status: 'observed' }],
  projection: [
    {
      date: '2026-12-08',
      opening_available: 120,
      arrivals: 0,
      expired: 0,
      consumed: 10,
      unmet: 0,
      closing_available: 110,
    },
  ],
  inbound: [
    {
      source_type: 'supplier_shipment',
      source_id: 's1',
      reference_code: 'SHP-100',
      quantity: 200,
      expected_arrival_date: '2026-12-12',
      status: 'confirmed',
      classification: 'confirmed',
      counted: true,
    },
    {
      source_type: 'transfer',
      source_id: 't1',
      reference_code: 'TRF-200',
      quantity: 50,
      expected_arrival_date: '2026-12-15',
      status: 'proposed',
      classification: 'proposed',
      counted: false,
    },
  ],
  days_of_cover: 12,
  projected_stockout_date: '2026-12-19',
  days_until_stockout: 12,
  reorder_point: 80,
  lead_time_days: 5,
  lead_time_known: true,
  safety_buffer_days: 3,
  horizon_days: 30,
  effective_horizon_days: 30,
  risk_level: 'critical',
  data_quality_status: 'sufficient',
  explanation: 'Stock is projected to run out in 12 days, before replenishment can arrive.',
};

export const NO_RISK = { critical: 0, high: 0, medium: 0, low: 0, unknown: 0 };
export const FAC_A: FacilitySummary = {
  ...FACILITY,
  region: 'North',
  priority_tier: 1,
  has_cold_chain_storage: false,
  latitude: 0,
  longitude: 0,
  location_is_synthetic: true,
  risk_counts: NO_RISK,
};
export const FAC_B: FacilitySummary = {
  ...FAC_A,
  id: 'f2',
  code: 'FAC-002',
  name: 'Southport Clinic',
  region: 'South',
};
export const MED_1: Medicine = {
  ...MEDICINE,
  active_ingredient: 'amoxicillin',
  units_per_pack: null,
  is_active: true,
};
export const MED_2: Medicine = {
  ...MED_1,
  id: 'm2',
  code: 'MED-2',
  name: 'Paracetamol',
  strength: '500 mg',
};
export const TREND: ConsumptionTrend = {
  meta: META,
  medicine: MEDICINE,
  unit: 'capsule',
  window_days: 30,
  start_date: '2026-11-07',
  end_date: '2026-12-06',
  facilities_in_scope: 2,
  points: [
    { date: '2026-12-04', quantity: 20, facilities_reported: 2, facilities_missing: 0 },
    { date: '2026-12-05', quantity: null, facilities_reported: 0, facilities_missing: 2 },
    { date: '2026-12-06', quantity: 15, facilities_reported: 1, facilities_missing: 1 },
  ],
  total_reported_quantity: 35,
  average_daily_quantity: 17.5,
};

export function page<T>(items: T[]) {
  return { items, total: items.length, page: 1, page_size: 25 };
}

export function analyticsPage<T>(items: T[]) {
  return { ...page(items), meta: META };
}

/** Stubbed API routes, matched in order: the first matching prefix (or exact URL) answers. */
export const ROUTES: [(url: string) => boolean, () => unknown][] = [
  [
    (url) => url.startsWith('/api/v1/auth/me'),
    () => ({
      user: {
        id: 'test-user',
        email: 'operator@example.org',
        display_name: 'Test Operator',
        status: 'active',
        must_change_password: false,
        organization_ids: [],
        facility_ids: [],
        roles: ['system_admin'],
        permissions: [
          'dashboard.read_network',
          'facility.read',
          'inventory.read',
          'forecast.read',
          'expiry.read',
          'redistribution.recommend',
          'procurement.recommendation.read',
          'transfer.proposal.read',
          'simulation.read',
          'audit.read',
          'user.role.assign',
        ],
      },
      csrf_token: 'csrf-token',
    }),
  ],
  [(url) => url.startsWith('/api/v1/dashboard/summary'), () => SUMMARY],
  [(url) => url.startsWith('/api/v1/consumption/trend'), () => TREND],
  [(url) => url.startsWith('/api/v1/facilities'), () => page([FAC_A, FAC_B])],
  [(url) => url.startsWith('/api/v1/medicines'), () => page([MED_1, MED_2])],
  [
    (url) => url.startsWith('/api/v1/transfers') || url.startsWith('/api/v1/procurement/proposals'),
    () => page([]),
  ],
  [(url) => url.startsWith('/api/v1/forecasts/stockout/f1/m1'), () => DETAIL],
  [(url) => url.startsWith('/api/v1/forecasts/stockout'), () => analyticsPage([ROW])],
  [(url) => url.startsWith('/api/v1/expiry/risks'), () => analyticsPage([EXPIRY])],
  [
    (url) => url === '/api/v1/meta',
    () => ({
      app_name: 'MediRelay Sentinel',
      version: '1',
      demo_mode: true,
      app_mode: 'demo',
      app_data_mode: 'synthetic',
      demo_actions_enabled: true,
      business_date: '2026-12-07',
      business_date_fixed: true,
      ai_provider_status: 'not_configured',
      supported_scenario_types: [],
      algorithm_versions: {},
      data_notice: 'Synthetic data only.',
    }),
  ],
];

export function stubApi() {
  const fetchMock = vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    const route = ROUTES.find(([matches]) => matches(url));
    return Promise.resolve(
      route
        ? jsonResponse(route[1]())
        : jsonResponse({ error: { code: 'NOT_FOUND', message: 'x', details: {} } }, 404),
    );
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

export function urls(fetchMock: ReturnType<typeof stubApi>): string[] {
  return fetchMock.mock.calls.map((call) => String(call[0]));
}
