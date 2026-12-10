import { render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AuthProvider } from '../../app/AuthProvider';
import { routes } from '../../app/router';
import { jsonResponse, renderWithProviders } from '../../test/render';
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
import { ExpiryPage } from '../expiry/ExpiryPage';
import { StockoutDetailPage } from '../forecasts/StockoutDetailPage';
import { StockoutForecastsPage } from '../forecasts/StockoutForecastsPage';
import { OverviewPage } from './OverviewPage';

afterEach(() => vi.unstubAllGlobals());

const FACILITY: FacilityRef = {
  id: 'f1',
  code: 'FAC-001',
  name: 'Northgate District Hospital',
  facility_type: 'district_hospital',
  status: 'active',
};
const MEDICINE: MedicineRef = {
  id: 'm1',
  code: 'MED-1',
  name: 'Amoxicillin',
  strength: '500 mg',
  dosage_form: 'capsule',
  route: 'oral',
  base_unit: 'capsule',
  storage_requirement: 'room_temperature',
};
const META: AnalyticsMeta = {
  as_of: '2026-12-07',
  algorithm_version: 'v1',
  policy: {},
  assumptions: ['Demand continues at the adjusted ADC.'],
  limitations: ['Synthetic data only.'],
  warnings: [],
  reason_codes: [],
};
const ROW: StockoutRiskRow = {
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
const EXPIRY: ExpiryRiskRow = {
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
const SUMMARY: DashboardSummary = {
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
const DETAIL: StockoutForecastDetail = {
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

const NO_RISK = { critical: 0, high: 0, medium: 0, low: 0, unknown: 0 };
const FAC_A: FacilitySummary = {
  ...FACILITY,
  region: 'North',
  priority_tier: 1,
  has_cold_chain_storage: false,
  latitude: 0,
  longitude: 0,
  location_is_synthetic: true,
  risk_counts: NO_RISK,
};
const FAC_B: FacilitySummary = {
  ...FAC_A,
  id: 'f2',
  code: 'FAC-002',
  name: 'Southport Clinic',
  region: 'South',
};
const MED_1: Medicine = {
  ...MEDICINE,
  active_ingredient: 'amoxicillin',
  units_per_pack: null,
  is_active: true,
};
const MED_2: Medicine = {
  ...MED_1,
  id: 'm2',
  code: 'MED-2',
  name: 'Paracetamol',
  strength: '500 mg',
};
const TREND: ConsumptionTrend = {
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

function page<T>(items: T[]) {
  return { items, total: items.length, page: 1, page_size: 25 };
}

function analyticsPage<T>(items: T[]) {
  return { ...page(items), meta: META };
}

/** Stubbed API routes, matched in order: the first matching prefix (or exact URL) answers. */
const ROUTES: [(url: string) => boolean, () => unknown][] = [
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

function stubApi() {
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

function urls(fetchMock: ReturnType<typeof stubApi>): string[] {
  return fetchMock.mock.calls.map((call) => String(call[0]));
}

describe('app shell with synthetic authentication', () => {
  it('opens / on the overview with the synthetic-data badge', async () => {
    stubApi();
    const router = createMemoryRouter(routes, { initialEntries: ['/'] });
    render(
      <QueryClientProvider
        client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
      >
        <AuthProvider>
          <RouterProvider router={router} />
        </AuthProvider>
      </QueryClientProvider>,
    );
    expect(await screen.findByRole('heading', { level: 1, name: 'Overview' })).toBeInTheDocument();
    expect(screen.getByText('DEMO MODE · SYNTHETIC DATA')).toBeInTheDocument();
    expect(screen.getByText('Regional Supply Operations')).toBeInTheDocument();
    expect(screen.queryByText(/sign out/i)).not.toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/overview');
  });
});

describe('OverviewPage', () => {
  it('renders KPI cards as links, widgets with descriptions and rows from the API', async () => {
    stubApi();
    renderWithProviders(<OverviewPage />);
    const critical = await screen.findByRole('link', { name: /Critical Pairs/ });
    expect(critical).toHaveAttribute('href', '/forecasts?risk_level=critical');
    expect(within(critical).getByText('3')).toBeInTheDocument();
    const href = (name: RegExp) => screen.getByRole('link', { name }).getAttribute('href');
    expect(href(/High-Risk Pairs/)).toBe('/forecasts?risk_level=high');
    expect(href(/Expiry Batches at Risk/)).toBe('/expiry');
    expect(screen.getByText('Batches, not units')).toBeInTheDocument();
    const pending = screen.getByRole('link', { name: /^Pending Approvals/ });
    expect(pending).toHaveAttribute('href', '/transfers?status=proposed');
    expect(within(pending).getByText('3')).toBeInTheDocument();
    expect(href(/Approved Transfers/)).toBe('/transfers');
    expect(href(/In Transit/)).toBe('/transfers?status=dispatched_simulated');
    expect(href(/Demand Anomalies/)).toBe('/anomalies');
    expect(href(/Procurement Actions/)).toBe(
      '/procurement?recommendation_status=order_recommended',
    );

    expect(
      screen.getByText('Facility–medicine pairs with the shortest projected stock cover.'),
    ).toBeInTheDocument();
    expect(
      screen.getByText('Batches nearing expiry with projected residual stock exposure.'),
    ).toBeInTheDocument();
    expect(
      screen.getByText('Latest simulated transfers, proposals, resets and inventory events.'),
    ).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Review approvals' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'View audit trail' })).toHaveAttribute(
      'href',
      '/activity',
    );
    expect(screen.getByRole('link', { name: 'View all critical items' })).toHaveAttribute(
      'href',
      '/forecasts?risk_level=critical',
    );

    const risks = screen.getByRole('table', { name: 'Critical stockout risks' });
    expect(within(risks).getByRole('link', { name: /Details/ })).toHaveAttribute(
      'href',
      '/forecasts/f1/m1',
    );
    expect(within(risks).getByText('12 days')).toBeInTheDocument();
    const expiry = screen.getByRole('table', { name: 'Upcoming expiry risks' });
    expect(within(expiry).getByRole('link', { name: /Details/ })).toHaveAttribute(
      'href',
      '/inventory/batches/b1',
    );
    const health = screen.getByRole('table', { name: 'Stockout risk per facility' });
    expect(within(health).getByRole('link', { name: /View Northgate/ })).toHaveAttribute(
      'href',
      '/facilities/f1',
    );
    expect(screen.getByText('Demo operator')).toBeInTheDocument();
    expect(screen.getByRole('table', { name: 'Critical stockout items' })).toBeInTheDocument();
  });

  it('shows unknown cover as text, never as 0 days', async () => {
    const unknownRow: StockoutRiskRow = {
      ...ROW,
      days_of_cover: null,
      days_until_stockout: null,
      projected_stockout_date: null,
      data_quality_status: 'insufficient',
      risk_level: 'unknown',
    };
    const fetchMock = stubApi();
    const base = fetchMock.getMockImplementation()!;
    fetchMock.mockImplementation((input: RequestInfo | URL) =>
      String(input).startsWith('/api/v1/dashboard/summary')
        ? Promise.resolve(jsonResponse({ ...SUMMARY, critical_items: [unknownRow] }))
        : base(input),
    );
    renderWithProviders(<OverviewPage />);
    const risks = await screen.findByRole('table', { name: 'Critical stockout risks' });
    expect(within(risks).getByText('Insufficient data')).toBeInTheDocument();
    expect(within(risks).getByText('Not projected')).toBeInTheDocument();
    expect(within(risks).queryByText(/^0 days/)).toBeNull();
  });

  it('sends filters to the dashboard and trend requests', async () => {
    const user = userEvent.setup();
    const fetchMock = stubApi();
    renderWithProviders(<OverviewPage />);
    await screen.findByRole('link', { name: /Critical Pairs/ });
    await waitFor(() =>
      expect(
        urls(fetchMock).some(
          (u) =>
            u.startsWith('/api/v1/consumption/trend') &&
            u.includes('medicine_id=m1') &&
            u.includes('window_days=30'),
        ),
      ).toBe(true),
    );
    expect(screen.getByLabelText('Trend medicine')).toHaveValue('m1');

    await user.selectOptions(screen.getByLabelText('Region'), 'South');
    await user.selectOptions(screen.getByLabelText('Time period'), '90');
    await user.selectOptions(screen.getByLabelText('Trend medicine'), 'm2');
    await waitFor(() =>
      expect(
        urls(fetchMock).some(
          (u) =>
            u.startsWith('/api/v1/dashboard/summary') &&
            u.includes('region=South') &&
            u.includes('window_days=90'),
        ),
      ).toBe(true),
    );
    await waitFor(() =>
      expect(
        urls(fetchMock).some(
          (u) =>
            u.startsWith('/api/v1/consumption/trend') &&
            u.includes('medicine_id=m2') &&
            u.includes('region=South') &&
            u.includes('window_days=90'),
        ),
      ).toBe(true),
    );
    await waitFor(() =>
      expect(screen.getByTestId('scope-summary')).toHaveTextContent(
        /South .* last 90 days · as of 7 Dec 2026/,
      ),
    );
  });

  it('filters facility options by region, carries the facility and resets', async () => {
    const user = userEvent.setup();
    const fetchMock = stubApi();
    const router = createMemoryRouter([{ path: '/', element: <OverviewPage /> }], {
      initialEntries: ['/?facility_id=f1&region=North'],
    });
    render(
      <QueryClientProvider
        client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
      >
        <RouterProvider router={router} />
      </QueryClientProvider>,
    );
    await screen.findByRole('link', { name: /Critical Pairs/ });
    expect(screen.getByLabelText('Facility')).toHaveValue('f1');
    expect(
      urls(fetchMock).some(
        (u) => u.startsWith('/api/v1/dashboard/summary') && u.includes('facility_id=f1'),
      ),
    ).toBe(true);
    expect(screen.getByRole('link', { name: /In Transit/ })).toHaveAttribute(
      'href',
      '/transfers?status=dispatched_simulated&facility_id=f1',
    );
    expect(screen.getByRole('link', { name: /Demand Anomalies/ })).toHaveAttribute(
      'href',
      '/anomalies?facility_id=f1',
    );

    await user.selectOptions(screen.getByLabelText('Region'), 'South');
    expect(router.state.location.search).toBe('?region=South');
    expect(screen.getByLabelText('Facility')).toHaveValue('');
    const options = within(screen.getByLabelText('Facility'))
      .getAllByRole('option')
      .map((o) => o.textContent);
    expect(options).toEqual(['All facilities', 'Southport Clinic']);

    await user.click(screen.getByRole('button', { name: 'Reset filters' }));
    expect(screen.getByLabelText('Region')).toHaveValue('');
    expect(screen.getByLabelText('Time period')).toHaveValue('30');
    expect(within(screen.getByLabelText('Facility')).getAllByRole('option')).toHaveLength(3);
  });

  it('shows trend gaps as missing data with a coverage note and a table alternative', async () => {
    const user = userEvent.setup();
    stubApi();
    renderWithProviders(<OverviewPage />);
    const chart = await screen.findByRole('img', { name: 'Consumption trend chart' });
    expect(chart).toHaveAccessibleDescription(
      /1 of 3 days have no reported data and appear as gaps/,
    );
    expect(screen.getByText(/Reporting coverage: on 2 of 3 days/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Show as table' }));
    const table = screen.getByRole('table', { name: 'Daily consumption trend' });
    expect(within(table).getByText('No data')).toBeInTheDocument();
    expect(within(table).getByText('20 capsule')).toBeInTheDocument();
    expect(within(table).queryByText(/^0 capsule/)).toBeNull();
  });

  it('switches the risk widgets to their charts', async () => {
    const user = userEvent.setup();
    stubApi();
    renderWithProviders(<OverviewPage />);
    await screen.findByRole('table', { name: 'Critical stockout risks' });
    const toggles = screen.getAllByRole('button', { name: 'Chart' });
    await user.click(toggles[0]!);
    expect(
      screen.getByRole('img', { name: 'Stockout risk distribution chart' }),
    ).toBeInTheDocument();
    await user.click(toggles[1]!);
    expect(screen.getByRole('img', { name: 'Expiry at risk chart' })).toBeInTheDocument();
  });

  it('shows an error with retry', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        Promise.resolve(
          jsonResponse({ error: { code: 'INTERNAL', message: 'Boom', details: {} } }, 500),
        ),
      ),
    );
    renderWithProviders(<OverviewPage />);
    const alert = await screen.findByRole('alert');
    expect(within(alert).getByRole('button', { name: 'Retry' })).toBeInTheDocument();
  });
});

describe('StockoutForecastsPage', () => {
  it('ignores invalid URL enums and rejects fractional horizons and pages', async () => {
    const fetchMock = stubApi();
    const router = createMemoryRouter(
      [{ path: '/forecasts', element: <StockoutForecastsPage /> }],
      {
        initialEntries: [
          '/forecasts?risk_level=not-a-risk&data_quality_status=unknown&horizon_days=12.5&page=2.5',
        ],
      },
    );
    render(
      <QueryClientProvider
        client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
      >
        <RouterProvider router={router} />
      </QueryClientProvider>,
    );

    await screen.findByRole('table', { name: 'Stockout forecasts' });
    expect(
      urls(fetchMock).some(
        (url) =>
          url.startsWith('/api/v1/forecasts/stockout?') &&
          url.includes('horizon_days=30') &&
          url.includes('page=1') &&
          !url.includes('risk_level=not-a-risk') &&
          !url.includes('data_quality_status=unknown'),
      ),
    ).toBe(true);
    expect(screen.getByLabelText('Risk level')).toHaveValue('');
    expect(screen.getByLabelText('Demand data quality')).toHaveValue('');
  });

  it('puts risk and demand data-quality filters into the request', async () => {
    const fetchMock = stubApi();
    renderWithProviders(<StockoutForecastsPage />);
    await screen.findByRole('table', { name: 'Stockout forecasts' });
    await userEvent.selectOptions(screen.getByLabelText('Risk level'), 'critical');
    await userEvent.selectOptions(screen.getByLabelText('Demand data quality'), 'insufficient');
    await waitFor(() =>
      expect(
        urls(fetchMock).some(
          (u) =>
            u.includes('risk_level=critical') && u.includes('data_quality_status=insufficient'),
        ),
      ).toBe(true),
    );
  });
});

describe('StockoutDetailPage', () => {
  it('renders the explanation and inbound counted state', async () => {
    stubApi();
    const router = createMemoryRouter(
      [{ path: '/forecasts/:facilityId/:medicineId', element: <StockoutDetailPage /> }],
      { initialEntries: ['/forecasts/f1/m1'] },
    );
    render(
      <QueryClientProvider
        client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
      >
        <RouterProvider router={router} />
      </QueryClientProvider>,
    );
    expect(await screen.findByText(DETAIL.explanation)).toBeInTheDocument();
    const inbound = screen.getByRole('table', { name: /Inbound supply/ });
    expect(within(inbound).getByText('Counted')).toBeInTheDocument();
    expect(within(inbound).getByText('Not counted')).toBeInTheDocument();
  });

  it('describes the history and projection charts and offers table alternatives', async () => {
    const user = userEvent.setup();
    stubApi();
    const router = createMemoryRouter(
      [{ path: '/forecasts/:facilityId/:medicineId', element: <StockoutDetailPage /> }],
      { initialEntries: ['/forecasts/f1/m1'] },
    );
    render(
      <QueryClientProvider
        client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
      >
        <RouterProvider router={router} />
      </QueryClientProvider>,
    );
    const history = await screen.findByRole('img', { name: /Consumption history .* chart/ });
    expect(history).toHaveAccessibleDescription(/1 observed days, 0 imputed days, 0 missing days/);
    const projection = screen.getByRole('img', { name: /Projected available stock .* chart/ });
    expect(projection).toHaveAccessibleDescription(/Projected stockout date: 19 Dec 2026/);

    expect(screen.queryByRole('table', { name: 'Daily consumption history' })).toBeNull();
    const toggles = screen.getAllByRole('button', { name: 'Show as table' });
    await user.click(toggles[0]!);
    expect(screen.getByRole('table', { name: 'Daily consumption history' })).toBeInTheDocument();
    await user.click(toggles[1]!);
    expect(screen.getByRole('table', { name: 'Daily stock projection' })).toBeInTheDocument();
  });
});

describe('ExpiryPage', () => {
  it('shows the API recommended action and offers the recipient search only when movable', async () => {
    const base = stubApi();
    const nearExpiry: ExpiryRiskRow = {
      ...EXPIRY,
      batch_id: 'b2',
      batch_number: 'LOT-888',
      days_to_expiry: 5,
      recommended_action: 'prepare_write_off',
    };
    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL) =>
        String(input).startsWith('/api/v1/expiry/risks')
          ? Promise.resolve(jsonResponse(analyticsPage([EXPIRY, nearExpiry])))
          : base(input),
      ),
    );
    renderWithProviders(<ExpiryPage />);
    const table = await screen.findByRole('table', { name: 'Expiry risks' });
    expect(within(table).getByRole('columnheader', { name: 'Recommended action' })).toBeVisible();
    const [, movable, nearRow] = within(table).getAllByRole('row');
    expect(within(movable!).getByText('Find a recipient')).toBeInTheDocument();
    expect(
      within(movable!).getByRole('link', { name: /Who can use this batch\? Batch LOT-777/ }),
    ).toHaveAttribute('href', '/redistribution/batch/b1');
    expect(within(nearRow!).getByText('Prepare write-off')).toBeInTheDocument();
    expect(within(nearRow!).queryByRole('link', { name: /Who can use this batch/ })).toBeNull();
  });

  it('requests the selected window and demand data-quality filter', async () => {
    const fetchMock = stubApi();
    renderWithProviders(<ExpiryPage />);
    await screen.findByRole('link', { name: 'LOT-777' });
    expect(urls(fetchMock).some((u) => u.includes('window_days=90'))).toBe(true);
    await userEvent.selectOptions(screen.getByLabelText('Expiry window'), '30');
    await waitFor(() =>
      expect(urls(fetchMock).some((u) => u.includes('window_days=30'))).toBe(true),
    );
    await userEvent.selectOptions(screen.getByLabelText('Demand data quality'), 'insufficient');
    await waitFor(() =>
      expect(
        urls(fetchMock).some(
          (u) => u.includes('window_days=30') && u.includes('data_quality_status=insufficient'),
        ),
      ).toBe(true),
    );
  });
});
