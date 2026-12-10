/** Shared fixtures, fetch stub and router for the transfer workflow, activity and reset tests. */
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render } from '@testing-library/react';
import { createMemoryRouter, RouterProvider, type RouteObject } from 'react-router';
import { vi } from 'vitest';
import { AuthContext } from '../../app/AuthContext';
import { jsonResponse } from '../render';
import type {
  AnalyticsMeta,
  DonorCandidate,
  FacilityRef,
  MedicineRef,
  MetaResponse,
  TransferDetail,
  TransferStatus,
} from '../../types/api';
import { TransferDetailPage } from '../../features/transfers/TransferDetailPage';

export const facility = (id: string, name: string): FacilityRef => ({
  id,
  code: id.toUpperCase(),
  name,
  facility_type: 'district_hospital',
  status: 'active',
});
export const DONOR = facility('d1', 'Donor One');
export const RECIPIENT = facility('r1', 'Riverside Clinic');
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
export const META_ANALYTICS: AnalyticsMeta = {
  as_of: '2026-12-07',
  algorithm_version: 'v1',
  policy: {},
  assumptions: [],
  limitations: [],
  warnings: [],
  reason_codes: [],
};
export const meta = (enabled: boolean): MetaResponse => ({
  app_name: 'MediRelay Sentinel',
  version: '1',
  demo_mode: true,
  app_mode: enabled ? 'demo' : 'readonly',
  app_data_mode: 'synthetic',
  demo_actions_enabled: enabled,
  business_date: '2026-12-07',
  business_date_fixed: true,
  ai_provider_status: 'not_configured',
  supported_scenario_types: [],
  algorithm_versions: {},
  data_notice: 'synthetic',
});

export const CANDIDATE: DonorCandidate = {
  donor: DONOR,
  status: 'feasible',
  is_preventive: true,
  transfer_quantity: 120,
  route_id: 'rt1',
  estimated_transport_days: 2,
  estimated_arrival_date: '2026-12-09',
  batches: [
    {
      batch_id: 'b1',
      batch_number: 'LOT-42',
      expires_on: '2027-03-01',
      available_quantity: 200,
      absorbable_units: 150,
      quantity: 100,
    },
    {
      batch_id: 'b2',
      batch_number: 'LOT-43',
      expires_on: '2027-04-01',
      available_quantity: 50,
      absorbable_units: 50,
      quantity: 0,
    },
  ],
  donor_usable_available_before: 500,
  donor_protected_quantity: 200,
  donor_surplus: 300,
  donor_usable_available_after: 380,
  units_rescued_from_expiry: 30,
  reason_codes: [],
  warnings: [],
};

export function transfer(status: TransferStatus): TransferDetail {
  return {
    id: 't1',
    proposal_code: 'TR-0001',
    donor: DONOR,
    recipient: RECIPIENT,
    medicine: MEDICINE,
    status,
    proposed_quantity: 100,
    estimated_transport_days: 2,
    proposed_arrival_date: '2026-12-09',
    expected_arrival_date: null,
    created_source: 'demo_ui',
    created_at: '2026-12-07T08:00:00Z',
    created_by_user_id: null,
    reviewed_by_label: null,
    reviewed_by_user_id: null,
    reviewed_at: null,
    dispatched_by_user_id: null,
    received_by_user_id: null,
    items: [
      {
        id: 'i1',
        inventory_batch_id: 'b1',
        batch_number: 'LOT-42',
        quantity: 100,
        expiry_date_at_proposal: '2027-03-01',
      },
    ],
    decision_summary: 'Donor has surplus.',
    evidence: CANDIDATE,
    algorithm_version: 'v1',
    notes: null,
    status_reason: null,
    reservations: [],
    history: [
      {
        id: 'a1',
        actor_type: 'demo_operator',
        actor_label: 'Demo Operator — simulated',
        actor_user_id: null,
        actor_role_code: null,
        scope_organization_ids: [],
        scope_facility_ids: [],
        action: 'TRANSFER_PROPOSED',
        entity_type: 'transfer_proposal',
        entity_id: 't1',
        before_state: null,
        after_state: { status: 'proposed' },
        reason: null,
        created_at: '2026-12-07T08:00:00Z',
      },
    ],
    revalidation: { checked_at: '2026-12-07T08:05:00Z', passed: true, reason_codes: [] },
  };
}

export type Handler = (url: string, init?: RequestInit) => Response | Promise<Response>;

export function stubFetch(handlers: Record<string, Handler | unknown>) {
  const mock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    const key = Object.keys(handlers)
      .sort((a, b) => b.length - a.length)
      .find((k) => `${method} ${url}`.startsWith(k));
    if (!key) {
      return Promise.resolve(
        jsonResponse({ error: { code: 'NOT_FOUND', message: 'x', details: {} } }, 404),
      );
    }
    const h = handlers[key];
    if (typeof h === 'function') return Promise.resolve((h as Handler)(url, init));
    return Promise.resolve(jsonResponse(h));
  });
  vi.stubGlobal('fetch', mock);
  return mock;
}

export function renderRoutes(routes: RouteObject[], entry: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: 0 } },
  });
  const router = createMemoryRouter(routes, { initialEntries: [entry] });
  render(
    <QueryClientProvider client={queryClient}>
      <AuthContext.Provider
        value={{
          meta: null,
          auth: {
            user: {
              id: 'test-user',
              email: 'operator@example.org',
              display_name: 'Test Operator',
              status: 'active',
              must_change_password: false,
              organization_ids: [],
              facility_ids: [],
              roles: ['system_admin'],
              permissions: ['user.role.assign'],
            },
            csrf_token: 'csrf-token',
          },
          loading: false,
          error: null,
          refresh: async () => true,
          clear: () => undefined,
        }}
      >
        <RouterProvider router={router} />
      </AuthContext.Provider>
    </QueryClientProvider>,
  );
  return router;
}

export const transferRoute: RouteObject = {
  path: '/transfers/:transferId',
  element: <TransferDetailPage />,
};

export function postCalls(mock: ReturnType<typeof stubFetch>) {
  return mock.mock.calls.filter((c) => (c[1] as RequestInit | undefined)?.method === 'POST');
}
