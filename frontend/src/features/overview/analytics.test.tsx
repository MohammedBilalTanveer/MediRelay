import { render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { routes } from '../../app/router';
import { jsonResponse, renderWithProviders } from '../../test/render';
import type {
  AnalyticsMeta,
  DashboardSummary,
  ExpiryRiskRow,
  FacilityRef,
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

function page<T>(items: T[]) {
  return { meta: META, items, total: items.length, page: 1, page_size: 25 };
}

function stubApi() {
  const fetchMock = vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.startsWith('/api/v1/dashboard/summary')) return Promise.resolve(jsonResponse(SUMMARY));
    if (url.startsWith('/api/v1/forecasts/stockout/f1/m1'))
      return Promise.resolve(jsonResponse(DETAIL));
    if (url.startsWith('/api/v1/forecasts/stockout'))
      return Promise.resolve(jsonResponse(page([ROW])));
    if (url.startsWith('/api/v1/expiry/risks'))
      return Promise.resolve(jsonResponse(page([EXPIRY])));
    if (url === '/api/v1/meta')
      return Promise.resolve(
        jsonResponse({ business_date: '2026-12-07', business_date_fixed: true }),
      );
    return Promise.resolve(
      jsonResponse({ error: { code: 'NOT_FOUND', message: 'x', details: {} } }, 404),
    );
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function urls(fetchMock: ReturnType<typeof stubApi>): string[] {
  return fetchMock.mock.calls.map((call) => String(call[0]));
}

describe('app shell without login', () => {
  it('opens / directly on the overview with the demo badge', async () => {
    stubApi();
    const router = createMemoryRouter(routes, { initialEntries: ['/'] });
    render(
      <QueryClientProvider
        client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
      >
        <RouterProvider router={router} />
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
  it('renders KPIs, links and critical rows from the API', async () => {
    stubApi();
    renderWithProviders(<OverviewPage />);
    const critical = await screen.findByRole('link', { name: /Stockout risk: Critical/ });
    expect(critical).toHaveAttribute('href', '/forecasts?risk_level=critical');
    expect(within(critical).getByText('3')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Expiry at-risk batches/ })).toHaveAttribute(
      'href',
      '/expiry?risk_level=high',
    );
    const table = screen.getByRole('table', { name: 'Critical stockout items' });
    expect(within(table).getByRole('link', { name: /Amoxicillin/ })).toHaveAttribute(
      'href',
      '/forecasts/f1/m1',
    );
    expect(screen.getByText('Demo operator')).toBeInTheDocument();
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
  it('puts the chosen risk level into the request', async () => {
    const fetchMock = stubApi();
    renderWithProviders(<StockoutForecastsPage />);
    await screen.findByRole('table', { name: 'Stockout forecasts' });
    await userEvent.selectOptions(screen.getByLabelText('Risk level'), 'critical');
    await waitFor(() =>
      expect(urls(fetchMock).some((u) => u.includes('risk_level=critical'))).toBe(true),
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

describe('Overview charts', () => {
  it('shows risk distribution and expiry summaries with table alternatives', async () => {
    const user = userEvent.setup();
    stubApi();
    renderWithProviders(<OverviewPage />);
    const chart = await screen.findByRole('img', { name: 'Stockout risk distribution chart' });
    expect(chart).toHaveAccessibleDescription(/Critical 3/);
    expect(screen.getByRole('img', { name: 'Expiry at risk chart' })).toBeInTheDocument();
    await user.click(screen.getAllByRole('button', { name: 'Show as table' })[0]!);
    const table = screen.getByRole('table', { name: 'Stockout risk distribution' });
    expect(within(table).getAllByRole('row')).toHaveLength(6);
  });
});

describe('ExpiryPage', () => {
  it('requests the selected window', async () => {
    const fetchMock = stubApi();
    renderWithProviders(<ExpiryPage />);
    await screen.findByRole('link', { name: 'LOT-777' });
    expect(urls(fetchMock).some((u) => u.includes('window_days=90'))).toBe(true);
    await userEvent.selectOptions(screen.getByLabelText('Expiry window'), '30');
    await waitFor(() =>
      expect(urls(fetchMock).some((u) => u.includes('window_days=30'))).toBe(true),
    );
  });
});
