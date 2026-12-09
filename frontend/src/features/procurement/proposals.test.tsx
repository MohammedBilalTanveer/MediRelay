import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider, type RouteObject } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { asFacilitySummary, asMedicine, jsonResponse } from '../../test/render';
import type {
  FacilityRef,
  MedicineRef,
  ProcurementProposal,
  ProcurementRecommendation,
  ProcurementStatus,
} from '../../types/api';
import { ProcurementPage } from './ProcurementPage';
import { ProposalDetailPage } from './ProposalDetailPage';

afterEach(() => vi.unstubAllGlobals());

const FACILITY: FacilityRef = {
  id: 'f1',
  code: 'F1',
  name: 'Riverside Clinic',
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
const SUPPLIER = { id: 's1', code: 'S1', name: 'MedSupply' };

const RECOMMENDATION: ProcurementRecommendation = {
  facility: FACILITY,
  medicine: MEDICINE,
  recommendation_status: 'order_recommended',
  lead_time_days: 5,
  lead_time_known: true,
  review_period_days: 7,
  planning_horizon_days: 30,
  adjusted_adc: 10,
  forecast_demand: 300,
  safety_stock: 50,
  target_stock: 350,
  usable_available_quantity: 20,
  qualifying_inbound_quantity: 0,
  projected_expiry_loss: 0,
  net_requirement: 330,
  conditional_inbound_quantity: 0,
  net_requirement_if_conditional_received: null,
  supplier: SUPPLIER,
  pack_size: 10,
  minimum_order_quantity: 100,
  suggested_order_quantity: 330,
  estimated_arrival_date: '2026-12-12',
  projected_stockout_date: '2026-12-09',
  stockout_before_supplier_arrival: false,
  reason_codes: [],
  warnings: [],
};

const META = {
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

function proposal(status: ProcurementStatus): ProcurementProposal {
  return {
    id: 'p1',
    proposal_code: 'PR-0001',
    facility: FACILITY,
    medicine: MEDICINE,
    status,
    requested_quantity: 330,
    recommended_quantity: 330,
    supplier: SUPPLIER,
    estimated_lead_time_days: 5,
    reason_summary: 'Stock cover below target.',
    evidence: RECOMMENDATION,
    shipment_id: null,
    created_source: 'demo_ui',
    created_at: '2026-12-07T08:00:00Z',
    created_by_user_id: null,
    reviewed_by_label: null,
    reviewed_by_user_id: null,
    reviewed_at: null,
    ordered_by_user_id: null,
    received_by_user_id: null,
    status_reason: null,
    history: [],
  };
}

function stubFetch(handlers: Record<string, unknown>) {
  const mock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const call = `${init?.method ?? 'GET'} ${String(input)}`;
    const key = Object.keys(handlers)
      .sort((a, b) => b.length - a.length)
      .find((k) => call.startsWith(k));
    if (!key) {
      return Promise.resolve(
        jsonResponse({ error: { code: 'NOT_FOUND', message: 'x', details: {} } }, 404),
      );
    }
    const h = handlers[key];
    return Promise.resolve(typeof h === 'function' ? (h as () => Response)() : jsonResponse(h));
  });
  vi.stubGlobal('fetch', mock);
  return mock;
}

function renderRoutes(routes: RouteObject[], entry: string) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={createMemoryRouter(routes, { initialEntries: [entry] })} />
    </QueryClientProvider>,
  );
}

const detailRoute: RouteObject = {
  path: '/procurement/proposals/:proposalId',
  element: <ProposalDetailPage />,
};

describe('procurement proposals', () => {
  it('sends combined supplier, region and search filters and resets them consistently', async () => {
    const user = userEvent.setup();
    const mock = stubFetch({
      'GET /api/v1/meta': META,
      'GET /api/v1/facilities': {
        items: [asFacilitySummary(FACILITY)],
        total: 1,
        page: 1,
        page_size: 100,
      },
      'GET /api/v1/medicines': {
        items: [asMedicine(MEDICINE)],
        total: 1,
        page: 1,
        page_size: 100,
      },
      'GET /api/v1/procurement/recommendations': {
        items: [RECOMMENDATION],
        total: 1,
        page: 1,
        page_size: 25,
        meta: {
          as_of: '2026-12-07',
          algorithm_version: 'v1',
          policy: {},
          assumptions: [],
          limitations: [],
          warnings: [],
          reason_codes: [],
        },
      },
    });
    renderRoutes([{ path: '/procurement', element: <ProcurementPage /> }], '/procurement?page=2');
    await screen.findByRole('table', { name: 'Procurement recommendations' });

    await user.type(screen.getByLabelText('Supplier'), 'MedSupply');
    await user.selectOptions(screen.getByLabelText('Region'), 'Northvale (synthetic)');
    await user.type(screen.getByLabelText('Search recommendations'), 'Amoxicillin');
    await waitFor(() => {
      const request = mock.mock.calls
        .map(([url]) => String(url))
        .find((url) => {
          if (!url.startsWith('/api/v1/procurement/recommendations?')) return false;
          const searchParams = new URL(url, 'http://localhost').searchParams;
          return (
            searchParams.get('supplier') === 'MedSupply' &&
            searchParams.get('region') === 'Northvale (synthetic)' &&
            searchParams.get('search') === 'Amoxicillin'
          );
        });
      expect(request).toBeDefined();
      if (!request) throw new Error('Filtered procurement request was not made.');
      const searchParams = new URL(request, 'http://localhost').searchParams;
      expect(searchParams.get('supplier')).toBe('MedSupply');
      expect(searchParams.get('region')).toBe('Northvale (synthetic)');
      expect(searchParams.get('search')).toBe('Amoxicillin');
      expect(searchParams.get('page')).toBe('1');
    });

    await user.click(screen.getByRole('button', { name: 'Reset filters' }));
    await waitFor(() =>
      expect(
        mock.mock.calls.some(([url]) => {
          const value = String(url);
          if (!value.startsWith('/api/v1/procurement/recommendations?')) return false;
          const searchParams = new URL(value, 'http://localhost').searchParams;
          return (
            !searchParams.has('supplier') &&
            !searchParams.has('region') &&
            !searchParams.has('search') &&
            searchParams.get('page') === '1'
          );
        }),
      ).toBe(true),
    );
  });

  it('creates a proposal from an order_recommended row with the editable quantity', async () => {
    const user = userEvent.setup();
    const mock = stubFetch({
      'GET /api/v1/meta': META,
      'GET /api/v1/facilities': {
        items: [asFacilitySummary(FACILITY)],
        total: 1,
        page: 1,
        page_size: 100,
      },
      'GET /api/v1/medicines': {
        items: [asMedicine(MEDICINE)],
        total: 1,
        page: 1,
        page_size: 100,
      },
      'GET /api/v1/procurement/recommendations': {
        items: [
          RECOMMENDATION,
          {
            ...RECOMMENDATION,
            recommendation_status: 'no_order_needed',
            medicine: { ...MEDICINE, id: 'm2' },
          },
        ],
        total: 2,
        page: 1,
        page_size: 25,
        meta: {
          as_of: '2026-12-07',
          algorithm_version: 'v1',
          policy: {},
          assumptions: [],
          limitations: [],
          warnings: [],
          reason_codes: [],
        },
      },
      'POST /api/v1/procurement/proposals': () => jsonResponse(proposal('proposed'), 201),
      'GET /api/v1/procurement/proposals/p1': proposal('proposed'),
    });
    renderRoutes(
      [{ path: '/procurement', element: <ProcurementPage /> }, detailRoute],
      '/procurement',
    );

    const buttons = await screen.findAllByRole('button', { name: /Create proposal/ });
    expect(buttons).toHaveLength(2);
    expect(buttons[1]).toBeDisabled();
    expect(screen.getAllByRole('button', { name: /Breakdown/ })).toHaveLength(2);
    await waitFor(() => expect(buttons[0]).toBeEnabled());
    await user.click(buttons[0]!);
    const dialog = screen.getByRole('dialog');
    const qty = within(dialog).getByLabelText(/Quantity/);
    expect(qty).toHaveValue(330);
    expect(within(dialog).getByText(/MedSupply/)).toBeInTheDocument();
    await user.clear(qty);
    await user.type(qty, '0');
    expect(within(dialog).getByRole('button', { name: /Create proposal/ })).toBeDisabled();
    await user.clear(qty);
    await user.type(qty, '400');
    await user.click(within(dialog).getByRole('button', { name: /Create proposal/ }));

    await screen.findByRole('heading', { level: 1, name: 'Procurement PR-0001' });
    const post = mock.mock.calls.find((c) => (c[1] as RequestInit | undefined)?.method === 'POST');
    expect(JSON.parse(String((post?.[1] as RequestInit).body))).toEqual({
      facility_id: 'f1',
      medicine_id: 'm1',
      quantity: 400,
      supplier_id: 's1',
    });
  });

  it('Breakdown opens a right drawer with that row values and closes on Escape', async () => {
    const user = userEvent.setup();
    stubFetch({
      'GET /api/v1/meta': META,
      'GET /api/v1/facilities': {
        items: [asFacilitySummary(FACILITY)],
        total: 1,
        page: 1,
        page_size: 100,
      },
      'GET /api/v1/medicines': {
        items: [asMedicine(MEDICINE)],
        total: 1,
        page: 1,
        page_size: 100,
      },
      'GET /api/v1/procurement/recommendations': {
        items: [{ ...RECOMMENDATION, pack_size: null }],
        total: 1,
        page: 1,
        page_size: 25,
        meta: {
          as_of: '2026-12-07',
          algorithm_version: 'v1',
          policy: {},
          assumptions: [],
          limitations: [],
          warnings: [],
          reason_codes: [],
        },
      },
    });
    renderRoutes([{ path: '/procurement', element: <ProcurementPage /> }], '/procurement');
    await user.click(await screen.findByRole('button', { name: /Breakdown/ }));
    const dialog = screen.getByRole('dialog', { name: 'Order breakdown' });
    expect(within(dialog).getByText('Raw net requirement')).toBeInTheDocument();
    expect(within(dialog).getAllByText('330 capsule', { selector: 'dd' })[0]).toBeInTheDocument();
    expect(within(dialog).getAllByText('Not available', { selector: 'dd' })[0]).toBeInTheDocument();
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('receive requires batch number and an expiry after the business date', async () => {
    const user = userEvent.setup();
    const mock = stubFetch({
      'GET /api/v1/meta': META,
      'GET /api/v1/procurement/proposals/p1': proposal('ordered_simulated'),
      'POST /api/v1/procurement/p1/receive-simulated': () =>
        jsonResponse(proposal('received_simulated')),
    });
    renderRoutes([detailRoute], '/procurement/proposals/p1');
    const trigger = await screen.findByRole('button', { name: 'Receive (simulated)' });
    await waitFor(() => expect(trigger).toBeEnabled());
    await user.click(trigger);
    const dialog = screen.getByRole('dialog');
    const confirm = within(dialog).getByRole('button', { name: 'Receive (simulated)' });
    expect(confirm).toBeDisabled();
    await user.type(within(dialog).getByLabelText('Batch number'), 'LOT-9');
    await user.type(within(dialog).getByLabelText('Expires on'), '2026-12-07');
    expect(confirm).toBeDisabled();
    await user.clear(within(dialog).getByLabelText('Expires on'));
    await user.type(within(dialog).getByLabelText('Expires on'), '2027-06-30');
    expect(confirm).toBeEnabled();
    await user.click(confirm);
    expect(await screen.findByText(/Procurement received \(simulated\)/)).toBeInTheDocument();
    const post = mock.mock.calls.find((c) => (c[1] as RequestInit | undefined)?.method === 'POST');
    expect(JSON.parse(String((post?.[1] as RequestInit).body))).toEqual({
      batch_number: 'LOT-9',
      expires_on: '2027-06-30',
    });
  });
});
