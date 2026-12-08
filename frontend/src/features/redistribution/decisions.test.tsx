import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor, within } from '@testing-library/react';
import type { ReactElement } from 'react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { NAV_GROUPS } from '../../components/layout/navItems';
import { asFacilitySummary, asMedicine, jsonResponse } from '../../test/render';
import type {
  AnalyticsMeta,
  BatchRow,
  DonorCandidate,
  FacilityRef,
  MedicineRef,
  ProcurementRecommendation,
} from '../../types/api';
import { ProcurementPage } from '../procurement/ProcurementPage';
import { RecipientOptionsPage } from './RecipientOptionsPage';
import { RedistributionPage } from './RedistributionPage';

afterEach(() => vi.unstubAllGlobals());

/** Mounts `element` at `routePath` while visiting `entry` (which may carry a query string). */
function renderAt(element: ReactElement, entry: string, routePath = entry.split('?')[0] ?? '/') {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: 0 } },
  });
  const router = createMemoryRouter([{ path: routePath, element }], { initialEntries: [entry] });
  return render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

const facility = (id: string, name: string): FacilityRef => ({
  id,
  code: id.toUpperCase(),
  name,
  facility_type: 'district_hospital',
  status: 'active',
});
const RECIPIENT = facility('r1', 'Riverside Clinic');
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
  assumptions: [],
  limitations: [],
  warnings: [],
  reason_codes: [],
};

const candidate = (over: Partial<DonorCandidate>): DonorCandidate => ({
  donor: facility('d1', 'Donor One'),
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
      quantity: 120,
    },
  ],
  donor_usable_available_before: 500,
  donor_protected_quantity: 200,
  donor_surplus: 300,
  donor_usable_available_after: 380,
  units_rescued_from_expiry: 30,
  reason_codes: [],
  warnings: [],
  ...over,
});

const FACILITIES = {
  items: [asFacilitySummary(RECIPIENT)],
  total: 1,
  page: 1,
  page_size: 100,
};
const MEDICINES = { items: [asMedicine(MEDICINE)], total: 1, page: 1, page_size: 100 };

function stubApi(handlers: Record<string, unknown>) {
  const fetchMock = vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    for (const [prefix, body] of Object.entries(handlers)) {
      if (url.startsWith(prefix)) return Promise.resolve(jsonResponse(body));
    }
    return Promise.resolve(
      jsonResponse({ error: { code: 'NOT_FOUND', message: 'x', details: {} } }, 404),
    );
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

describe('navigation', () => {
  it('lists Redistribution, Procurement and Approvals under Actions', () => {
    const actions = NAV_GROUPS.find((g) => g.label === 'Actions');
    expect(actions?.items.map((item) => item.label)).toEqual([
      'Redistribution',
      'Procurement',
      'Approvals',
    ]);
  });
});

describe('RedistributionPage', () => {
  it('shows an empty state until a recipient is chosen', () => {
    stubApi({ '/api/v1/facilities': FACILITIES, '/api/v1/medicines': MEDICINES });
    renderAt(<RedistributionPage />, '/redistribution');
    expect(screen.getByText('No recipient selected.')).toBeInTheDocument();
  });

  it('lists critical shortages and loads donors for the chosen one', async () => {
    const fetchMock = stubApi({
      '/api/v1/facilities': FACILITIES,
      '/api/v1/medicines': MEDICINES,
      '/api/v1/forecasts/stockout': {
        meta: META,
        items: [
          {
            facility: RECIPIENT,
            medicine: MEDICINE,
            usable_available_quantity: 120,
            adjusted_adc: 40,
            days_of_cover: 3,
            projected_stockout_date: '2026-12-10',
            days_until_stockout: 3,
            lead_time_days: 14,
            lead_time_known: true,
            risk_level: 'critical',
            data_quality_status: 'sufficient',
            reason_codes: [],
          },
        ],
        total: 1,
        page: 1,
        page_size: 12,
      },
    });
    renderAt(<RedistributionPage />, '/redistribution');
    const table = await screen.findByRole('table', { name: 'Critical facility–medicine pairs' });
    await userEvent.click(within(table).getByRole('button', { name: /^Find donors/ }));
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some((call) => String(call[0]).includes('/redistribution/options')),
      ).toBe(true),
    );
    expect(
      String(fetchMock.mock.calls.find((c) => String(c[0]).includes('/forecasts/stockout'))?.[0]),
    ).toContain('risk_level=critical');
  });

  it('renders candidates in API order with feasible, rejected and late labels', async () => {
    const fetchMock = stubApi({
      '/api/v1/facilities': FACILITIES,
      '/api/v1/medicines': MEDICINES,
      '/api/v1/redistribution/options': {
        meta: META,
        recipient: {
          facility: RECIPIENT,
          medicine: MEDICINE,
          usable_available_quantity: 80,
          adjusted_adc: 10,
          projected_stockout_date: '2026-12-12',
          recipient_gap: 220,
          horizon_days: 30,
        },
        candidates: [
          candidate({ donor: facility('d2', 'Zeta Donor') }),
          candidate({
            donor: facility('d1', 'Alpha Donor'),
            is_preventive: false,
            estimated_arrival_date: '2026-12-20',
          }),
          candidate({
            donor: facility('d3', 'Mid Donor'),
            status: 'rejected',
            is_preventive: false,
            transfer_quantity: 0,
            batches: [],
            reason_codes: ['DONOR_PROTECTED_STOCK_BREACH', 'SOMETHING_NEW'],
          }),
        ],
      },
    });
    renderAt(
      <RedistributionPage />,
      '/redistribution?facility_id=r1&medicine_id=m1&horizon_days=45',
    );

    const headings = await screen.findAllByRole('heading', { level: 3 });
    expect(headings.map((h) => h.textContent)).toEqual(['Zeta Donor', 'Alpha Donor', 'Mid Donor']);

    expect(screen.getAllByText('Feasible')).toHaveLength(2);
    expect(screen.getByText('Rejected')).toBeInTheDocument();
    expect(screen.getAllByText('Preventive')).toHaveLength(1);
    expect(screen.getAllByText('Arrives after projected stockout')).toHaveLength(1);
    expect(screen.getByText(/breach the donor's protected stock/)).toBeInTheDocument();
    expect(screen.getByText('SOMETHING_NEW')).toBeInTheDocument();
    expect(screen.getAllByText('Batch breakdown (1)')).toHaveLength(2);

    const url = fetchMock.mock.calls
      .map((call) => String(call[0]))
      .find((u) => u.startsWith('/api/v1/redistribution/options'));
    expect(url).toContain('recipient_facility_id=r1');
    expect(url).toContain('medicine_id=m1');
    expect(url).toContain('horizon_days=45');
  });

  it('shows a clear no-gap state', async () => {
    stubApi({
      '/api/v1/facilities': FACILITIES,
      '/api/v1/medicines': MEDICINES,
      '/api/v1/redistribution/options': {
        meta: { ...META, reason_codes: ['NO_RECIPIENT_GAP'] },
        recipient: {
          facility: RECIPIENT,
          medicine: MEDICINE,
          usable_available_quantity: 900,
          adjusted_adc: 1,
          projected_stockout_date: null,
          recipient_gap: 0,
          horizon_days: 30,
        },
        candidates: [],
      },
    });
    renderAt(<RedistributionPage />, '/redistribution?facility_id=r1&medicine_id=m1');
    expect(await screen.findByText(/no projected shortage/)).toBeInTheDocument();
  });
});

describe('RecipientOptionsPage', () => {
  it('renders the batch summary and recipient candidates', async () => {
    const batch: BatchRow = {
      id: 'b1',
      facility: facility('d1', 'Donor One'),
      medicine: MEDICINE,
      batch_number: 'LOT-42',
      manufactured_on: null,
      expires_on: '2027-01-15',
      days_to_expiry: 39,
      on_hand_quantity: 500,
      reserved_quantity: 0,
      available_quantity: 500,
      status: 'available',
      is_usable: true,
      is_expired: false,
      storage_condition_status: null,
      source_reference: null,
    };
    const fetchMock = stubApi({
      '/api/v1/redistribution/recipient-options': {
        meta: META,
        batch,
        candidates: [
          {
            recipient: RECIPIENT,
            status: 'feasible',
            is_preventive: true,
            transfer_quantity: 90,
            estimated_arrival_date: '2026-12-10',
            absorbable_units: 95,
            recipient_gap: 120,
            reason_codes: [],
          },
        ],
      },
    });
    renderAt(
      <RecipientOptionsPage />,
      '/redistribution/batch/b1',
      '/redistribution/batch/:batchId',
    );
    expect(await screen.findByText('Riverside Clinic')).toBeInTheDocument();
    expect(screen.getByText('LOT-42')).toBeInTheDocument();
    expect(screen.getByText('Feasible')).toBeInTheDocument();
    expect(String(fetchMock.mock.calls[0]?.[0])).toContain('/redistribution/recipient-options');
  });
});

const REC: ProcurementRecommendation = {
  facility: RECIPIENT,
  medicine: MEDICINE,
  recommendation_status: 'order_recommended',
  lead_time_days: 14,
  lead_time_known: true,
  review_period_days: 7,
  planning_horizon_days: 21,
  adjusted_adc: 10,
  forecast_demand: 210,
  safety_stock: 40,
  target_stock: 250,
  usable_available_quantity: 80,
  qualifying_inbound_quantity: 20,
  projected_expiry_loss: 5,
  net_requirement: 155,
  conditional_inbound_quantity: 60,
  net_requirement_if_conditional_received: 95,
  supplier: { id: 's1', code: 'SUP-1', name: 'MediSupply Co' },
  pack_size: 100,
  minimum_order_quantity: 200,
  suggested_order_quantity: 200,
  estimated_arrival_date: '2026-12-21',
  projected_stockout_date: '2026-12-15',
  stockout_before_supplier_arrival: true,
  reason_codes: ['MOQ_APPLIED'],
  warnings: [],
};

describe('ProcurementPage', () => {
  it('renders rows, the late-arrival flag and the calculation trail', async () => {
    stubApi({
      '/api/v1/facilities': FACILITIES,
      '/api/v1/medicines': MEDICINES,
      '/api/v1/procurement/recommendations': {
        items: [REC],
        total: 1,
        page: 1,
        page_size: 25,
        meta: META,
      },
    });
    renderAt(<ProcurementPage />, '/procurement');
    expect(await screen.findByText('MediSupply Co')).toBeInTheDocument();
    expect(screen.getByText('Arrives after stockout')).toBeInTheDocument();
    expect(screen.getByText('pack 100 · MOQ 200')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: /Breakdown/ }));
    const trail = screen.getByRole('dialog', { name: 'Order breakdown' });
    for (const label of [
      'Forecast demand',
      'Safety stock',
      'Target stock',
      'Qualifying inbound',
      'Projected expiry loss',
      'Conditional inbound (not counted)',
      'Net if conditional received',
      'Review period',
    ]) {
      expect(within(trail).getByText(label)).toBeInTheDocument();
    }
    expect(
      within(trail).getByText('The quantity was raised to the supplier minimum order.'),
    ).toBeInTheDocument();
  });

  it('puts filter changes into the request URL', async () => {
    const fetchMock = stubApi({
      '/api/v1/facilities': FACILITIES,
      '/api/v1/medicines': MEDICINES,
      '/api/v1/procurement/recommendations': {
        items: [REC],
        total: 1,
        page: 1,
        page_size: 25,
        meta: META,
      },
    });
    renderAt(<ProcurementPage />, '/procurement');
    await screen.findByText('MediSupply Co');
    await userEvent.selectOptions(
      screen.getByLabelText('Recommendation status'),
      'order_recommended',
    );
    await waitFor(() => {
      const urls = fetchMock.mock.calls.map((call) => String(call[0]));
      expect(urls.some((u) => u.includes('recommendation_status=order_recommended'))).toBe(true);
    });
  });
});
