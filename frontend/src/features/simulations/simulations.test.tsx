import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { asFacilitySummary, asMedicine, jsonResponse } from '../../test/render';
import type {
  AnalyticsMeta,
  FacilityRef,
  MedicineRef,
  ScenarioComparison,
  ScenarioRun,
} from '../../types/api';
import { SIMULATION_LABEL } from '../../types/api';
import { CrisisLabPage } from './CrisisLabPage';
import { ScenarioDetailPage } from './ScenarioDetailPage';

afterEach(() => vi.unstubAllGlobals());

const RH01: FacilityRef = {
  id: 'f-rh01',
  code: 'NV-RH01',
  name: 'Northvale Regional Hospital',
  facility_type: 'regional_hospital',
  status: 'active',
};
const CMS07: FacilityRef = {
  id: 'f-cms07',
  code: 'NV-CMS07',
  name: 'Northvale Central Medical Store',
  facility_type: 'central_store',
  status: 'active',
};
const ORS: MedicineRef = {
  id: 'm-ors',
  code: 'ORS',
  name: 'Oral rehydration salts sachet 20.5 g',
  strength: '20.5 g',
  dosage_form: 'sachet',
  route: 'oral',
  base_unit: 'sachet',
  storage_requirement: 'room_temperature',
};
const META_APP = {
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
  data_notice: 'x',
};
const META: AnalyticsMeta = {
  as_of: '2026-12-07',
  algorithm_version: 'scenario-1.0.0',
  policy: {},
  assumptions: [],
  limitations: [],
  warnings: [],
  reason_codes: [],
};
const RUN: ScenarioRun = {
  id: 'run-1',
  name: 'ORS surge',
  as_of: '2026-12-07',
  event_types: ['demand_surge'],
  created_source: 'demo_ui',
  created_at: '2026-12-07T10:00:00Z',
  events: [{ type: 'demand_surge', facility_id: RH01.id, medicine_id: ORS.id, multiplier: 3 }],
  horizon_days: 30,
  algorithm_version: 'scenario-1.0.0',
  snapshot_sha256: 'abcdef1234567890',
  results_sha256: '0123',
  live_inventory_unchanged: true,
  simulation_label: SIMULATION_LABEL,
};
const counts = (critical: number) => ({ critical, high: 1, medium: 0, low: 5, unknown: 0 });
const COMPARISON: ScenarioComparison = {
  meta: META,
  simulation_label: SIMULATION_LABEL,
  summary: { pairs_evaluated: 7, changed_pairs: 1, newly_critical_or_high: 1 },
  risk_counts: { baseline: counts(0), scenario: counts(1) },
  per_medicine: [
    {
      medicine: ORS,
      baseline_unmet_units: 0,
      scenario_unmet_units: 120,
      baseline_expiry_residual_units: 0,
      scenario_expiry_residual_units: 0,
      baseline_procurement_units: 0,
      scenario_procurement_units: 300,
    },
  ],
  facility_effects: [{ facility: RH01, baseline: counts(0), scenario: counts(1) }],
  changed_pairs: [
    {
      facility: RH01,
      medicine: ORS,
      baseline_risk: 'low',
      scenario_risk: 'critical',
      baseline_stockout_date: null,
      scenario_stockout_date: '2026-12-12',
      recommended_action: { type: 'redistribution', donor: CMS07, quantity: 200 },
      baseline_recommended_action: { type: 'none', donor: null, quantity: null },
      baseline_days_of_cover: 40,
      scenario_days_of_cover: 5,
      baseline_unmet_units: 0,
      scenario_unmet_units: 120,
      baseline_expiry_residual_units: 0,
      scenario_expiry_residual_units: 0,
    },
  ],
};

type Handler = unknown | ((url: string, init?: RequestInit) => unknown);

/** Keys are "METHOD /path-prefix"; the first matching prefix wins. */
function stubApi(handlers: Record<string, Handler>) {
  const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = (init?.method ?? 'GET').toUpperCase();
    for (const [key, body] of Object.entries(handlers)) {
      const [m, prefix] = key.split(' ');
      if (m === method && prefix && url.startsWith(prefix)) {
        const value = typeof body === 'function' ? body(url, init) : body;
        return Promise.resolve(jsonResponse(value, method === 'POST' ? 201 : 200));
      }
    }
    return Promise.resolve(
      jsonResponse({ error: { code: 'NOT_FOUND', message: 'Not found', details: {} } }, 404),
    );
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function lists() {
  return {
    'GET /api/v1/meta': META_APP,
    'GET /api/v1/facilities': {
      items: [asFacilitySummary(RH01), asFacilitySummary(CMS07)],
      total: 2,
      page: 1,
      page_size: 100,
    },
    'GET /api/v1/medicines': {
      items: [asMedicine(ORS)],
      total: 1,
      page: 1,
      page_size: 100,
    },
    'GET /api/v1/network/overview': {
      meta: META,
      coordinate_system: 'schematic_normalised',
      location_is_synthetic: true,
      nodes: [],
      edges: [],
      transfers: [],
    },
  };
}

function renderAt(path: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: 0 } },
  });
  const router = createMemoryRouter(
    [
      { path: '/simulations', element: <CrisisLabPage /> },
      { path: '/simulations/:scenarioId', element: <ScenarioDetailPage /> },
      { path: '/transfers/:id', element: <p>Transfer page</p> },
    ],
    { initialEntries: [path] },
  );
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}

describe('CrisisLabPage', () => {
  it('shows the simulation-only banner and an empty history', async () => {
    stubApi({
      ...lists(),
      'GET /api/v1/simulations': { items: [], total: 0, page: 1, page_size: 20 },
    });
    renderAt('/simulations');
    expect(screen.getByText(SIMULATION_LABEL)).toBeInTheDocument();
    expect(await screen.findByText('No scenarios yet')).toBeInTheDocument();
  });

  it('validates the form before sending anything', async () => {
    const fetchMock = stubApi({
      ...lists(),
      'GET /api/v1/simulations': { items: [], total: 0, page: 1, page_size: 20 },
    });
    renderAt('/simulations');
    const run = await screen.findByRole('button', { name: 'Run simulation' });
    await waitFor(() => expect(run).toBeEnabled());
    await userEvent.click(run);
    expect(await screen.findByText(/Name must be 3–120 characters/)).toBeInTheDocument();
    expect(screen.getByText('Choose a facility and a medicine.')).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false);
  });

  it('runs a demand-surge scenario and opens its comparison', async () => {
    let posted: unknown = null;
    stubApi({
      ...lists(),
      'GET /api/v1/simulations/run-1/comparison': COMPARISON,
      'GET /api/v1/simulations/run-1': RUN,
      'GET /api/v1/simulations': { items: [], total: 0, page: 1, page_size: 20 },
      'POST /api/v1/simulations/run': (_url: string, init?: RequestInit) => {
        posted = JSON.parse(String(init?.body));
        return RUN;
      },
    });
    const router = renderAt('/simulations');
    await userEvent.type(screen.getByRole('textbox', { name: 'Scenario name' }), 'ORS surge');
    await screen.findByRole('option', { name: /Northvale Regional Hospital/ });
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Facility' }), RH01.id);
    await screen.findByRole('option', { name: ORS.name });
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Medicine' }), ORS.id);
    const multiplier = screen.getByRole('spinbutton', { name: /Demand multiplier/ });
    await userEvent.clear(multiplier);
    await userEvent.type(multiplier, '3');
    const run = screen.getByRole('button', { name: 'Run simulation' });
    await waitFor(() => expect(run).toBeEnabled());
    await userEvent.click(run);

    await waitFor(() => expect(router.state.location.pathname).toBe('/simulations/run-1'));
    expect(posted).toEqual({
      name: 'ORS surge',
      horizon_days: 30,
      events: [{ type: 'demand_surge', facility_id: RH01.id, medicine_id: ORS.id, multiplier: 3 }],
    });
    expect(await screen.findByRole('heading', { name: 'ORS surge' })).toBeInTheDocument();
  });

  it('resets the scenario form without sending anything', async () => {
    const fetchMock = stubApi({
      ...lists(),
      'GET /api/v1/simulations': { items: [], total: 0, page: 1, page_size: 20 },
    });
    renderAt('/simulations');
    expect(screen.getByRole('heading', { name: 'Crisis Simulation Lab' })).toBeInTheDocument();
    const name = screen.getByRole('textbox', { name: 'Scenario name' });
    await userEvent.type(name, 'Draft');
    await userEvent.click(screen.getByRole('button', { name: 'Add event' }));
    expect(screen.getAllByRole('combobox', { name: 'Event type' })).toHaveLength(2);
    await userEvent.click(screen.getByRole('button', { name: 'Reset scenario' }));
    expect(name).toHaveValue('');
    expect(screen.getAllByRole('combobox', { name: 'Event type' })).toHaveLength(1);
    expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false);
  });

  it('disables running in read-only mode and says why', async () => {
    stubApi({
      ...lists(),
      'GET /api/v1/meta': { ...META_APP, app_mode: 'readonly', demo_actions_enabled: false },
      'GET /api/v1/simulations': { items: [], total: 0, page: 1, page_size: 20 },
    });
    renderAt('/simulations');
    expect(await screen.findByText(/read-only mode/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Run simulation' })).toBeDisabled();
  });
});

describe('ScenarioDetailPage', () => {
  it('shows the comparison and proposes a transfer rebuilt from live data', async () => {
    let posted: unknown = null;
    stubApi({
      ...lists(),
      'GET /api/v1/simulations/run-1/comparison': COMPARISON,
      'GET /api/v1/simulations/run-1': RUN,
      'POST /api/v1/simulations/run-1/proposals': (_url: string, init?: RequestInit) => {
        posted = JSON.parse(String(init?.body));
        return {
          id: 't-9',
          proposal_code: 'TR-0009',
          status: 'proposed',
          donor: CMS07,
          recipient: RH01,
          medicine: ORS,
          proposed_quantity: 180,
          estimated_transport_days: 2,
          proposed_arrival_date: '2026-12-09',
          expected_arrival_date: null,
          created_source: 'demo_ui',
          created_at: '2026-12-07T10:00:00Z',
          reviewed_by_label: null,
          reviewed_at: null,
          items: [],
          decision_summary: 'Rebuilt from current synthetic inventory.',
          evidence: { seeded: true, note: 'Created from a scenario recommendation.' },
          algorithm_version: 'redistribution-1.0.0',
          notes: null,
          status_reason: null,
          reservations: [],
          history: [],
          revalidation: null,
        };
      },
    });
    renderAt('/simulations/run-1');

    expect(await screen.findByRole('heading', { name: 'ORS surge' })).toBeInTheDocument();
    expect(screen.getByText(SIMULATION_LABEL)).toBeInTheDocument();
    expect(
      await screen.findByText(/Oral rehydration salts sachet 20.5 g demand ×3 at Northvale/),
    ).toBeInTheDocument();
    const changes = await screen.findByRole('table', { name: /Changed facility-medicine pairs/ });
    expect(within(changes).getByText('Transfer 200 from NV-CMS07')).toBeInTheDocument();
    // Strength is not repeated when the catalogue name already contains it.
    expect(within(changes).queryByText(/20\.5 g 20\.5 g/)).toBeNull();

    await userEvent.click(within(changes).getByRole('button', { name: 'Propose transfer' }));
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByText(/re-runs the live redistribution check/)).toBeInTheDocument();
    await userEvent.click(
      within(dialog).getByRole('button', { name: 'Create simulated proposal' }),
    );

    expect(await screen.findByRole('link', { name: 'TR-0009' })).toHaveAttribute(
      'href',
      '/transfers/t-9',
    );
    expect(posted).toEqual({
      recipient_facility_id: RH01.id,
      medicine_id: ORS.id,
      donor_facility_id: CMS07.id,
    });
  });
});
