import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { jsonResponse, renderWithProviders } from '../../test/render';
import type {
  AnalyticsMeta,
  FacilityDetail,
  FacilityInventorySummary,
  FacilityRef,
  FacilitySummary,
  MedicineRef,
} from '../../types/api';
import { FacilitiesPage } from './FacilitiesPage';
import { FacilityDetailPage } from './FacilityDetailPage';

const REF: FacilityRef = {
  id: 'f1',
  code: 'FAC-001',
  name: 'Northgate District Hospital',
  facility_type: 'district_hospital',
  status: 'active',
};

const FACILITY: FacilitySummary = {
  ...REF,
  region: 'North',
  priority_tier: 2,
  has_cold_chain_storage: true,
  latitude: 1.5,
  longitude: 2.5,
  location_is_synthetic: true,
  risk_counts: { critical: 3, high: 1, medium: 0, low: 7, unknown: 2 },
};

const UNASSESSED: FacilitySummary = {
  ...FACILITY,
  id: 'f2',
  code: 'FAC-002',
  name: 'Eastside Clinic',
  has_cold_chain_storage: false,
  risk_counts: null,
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
  algorithm_version: 'stockout-1.0.0',
  policy: {},
  assumptions: [],
  limitations: ['Consumption history is synthetic.'],
  warnings: [{ code: 'LOW_HISTORY', message: 'Short history for one medicine.' }],
  reason_codes: [],
};

afterEach(() => vi.unstubAllGlobals());

describe('FacilitiesPage', () => {
  it('renders API values and sends filter changes in the request URL', async () => {
    const fetchMock = vi.fn(() =>
      Promise.resolve(
        jsonResponse({ items: [FACILITY, UNASSESSED], total: 2, page: 1, page_size: 25 }),
      ),
    );
    vi.stubGlobal('fetch', fetchMock);
    renderWithProviders(<FacilitiesPage />, '/facilities');

    const link = await screen.findByRole('link', { name: 'Northgate District Hospital' });
    expect(link).toHaveAttribute('href', '/facilities/f1');
    expect(screen.getByText('FAC-001')).toBeInTheDocument();
    expect(screen.getByText('Not assessed')).toBeInTheDocument();
    expect(screen.getByText('Critical')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/facilities?page=1&page_size=25',
      expect.anything(),
    );

    await userEvent.selectOptions(screen.getByLabelText('Facility type'), 'central_store');
    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/v1/facilities?facility_type=central_store&page=1&page_size=25',
        expect.anything(),
      ),
    );
  });

  it('shows stock health as a bar with a text alternative and a legend', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        Promise.resolve(
          jsonResponse({ items: [FACILITY, UNASSESSED], total: 2, page: 1, page_size: 25 }),
        ),
      ),
    );
    renderWithProviders(<FacilitiesPage />, '/facilities');
    expect(
      await screen.findByRole('img', {
        name: 'Stock health: 3 critical, 1 high, 0 medium, 7 low, 2 unknown',
      }),
    ).toBeInTheDocument();
    expect(screen.getByRole('list', { name: 'Legend' })).toBeInTheDocument();
    expect(screen.getByText('3 critical · 1 high · 7 low · 2 unknown')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /View details for Northgate/ })).toHaveAttribute(
      'href',
      '/facilities/f1',
    );
  });

  it('shows an empty state', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(jsonResponse({ items: [], total: 0, page: 1, page_size: 25 }))),
    );
    renderWithProviders(<FacilitiesPage />, '/facilities');
    expect(await screen.findByText('No facilities match these filters.')).toBeInTheDocument();
  });

  it('shows the API error message with a retry button', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        Promise.resolve(
          jsonResponse({ error: { code: 'INTERNAL_ERROR', message: 'Boom', details: {} } }, 500),
        ),
      ),
    );
    renderWithProviders(<FacilitiesPage />, '/facilities');
    const alert = await screen.findByRole('alert');
    expect(within(alert).getByText('Boom')).toBeInTheDocument();
    expect(within(alert).getByRole('button', { name: 'Retry' })).toBeInTheDocument();
  });
});

describe('FacilityDetailPage', () => {
  const DETAIL: FacilityDetail = {
    ...FACILITY,
    open_transfers_in: 4,
    open_transfers_out: 2,
    batch_count: 12,
  };
  const SUMMARY: FacilityInventorySummary = {
    meta: META,
    facility: REF,
    items: [
      {
        medicine: MEDICINE,
        on_hand_total: 1200,
        usable_quantity: 1000,
        reserved_quantity: 100,
        usable_available_quantity: 900,
        blocked_quantity: 50,
        expired_quantity: 150,
        batch_count: 3,
        nearest_expiry: '2027-01-15',
        days_of_cover: null,
        risk_level: 'unknown',
      },
    ],
  };

  it('renders inventory rows, em dash for null days of cover, and calculation notes', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL) =>
        Promise.resolve(
          String(input).endsWith('/inventory-summary')
            ? jsonResponse(SUMMARY)
            : jsonResponse(DETAIL),
        ),
      ),
    );
    renderWithProviders(<FacilityDetailPage />, '/facilities/:facilityId');
    // Route param is literal ":facilityId" in this harness; the mocked API ignores it.
    const link = await screen.findByRole('link', { name: 'Amoxicillin' });
    expect(link).toHaveAttribute('href', '/inventory?facility_id=f1&medicine_id=m1');
    const row = link.closest('tr') as HTMLElement;
    expect(within(row).getByText('1,200')).toBeInTheDocument();
    // ARIA forbids naming a generic <span>, so the dash is hidden and the meaning is real text.
    expect(within(row).getByText('not calculable')).toHaveClass('sr-only');
    expect(within(row).getByText('—')).toHaveAttribute('aria-hidden', 'true');
    expect(within(row).getByText('Unknown')).toBeInTheDocument();
    expect(screen.getByText('How this was calculated')).toBeInTheDocument();
    expect(screen.getByText('stockout-1.0.0')).toBeInTheDocument();
    expect(screen.getByText('Consumption history is synthetic.')).toBeInTheDocument();
    expect(screen.getByText(/Short history for one medicine/)).toBeInTheDocument();
    expect(screen.queryByText(/total units/i)).not.toBeInTheDocument();
  });

  it('shows a clear message for a missing facility', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        Promise.resolve(
          jsonResponse(
            { error: { code: 'NOT_FOUND', message: 'No such facility', details: {} } },
            404,
          ),
        ),
      ),
    );
    renderWithProviders(<FacilityDetailPage />, '/facilities/:facilityId');
    const alert = await screen.findByRole('alert');
    expect(within(alert).getByText('This facility could not be found.')).toBeInTheDocument();
  });
});
