import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { asFacilitySummary, jsonResponse, renderWithProviders } from '../../test/render';
import type { BatchDetail, BatchRow, FacilityRef, MedicineRef } from '../../types/api';
import { BatchDetailPage } from './BatchDetailPage';
import { InventoryPage } from './InventoryPage';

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
const BATCH: BatchRow = {
  id: 'b1',
  facility: FACILITY,
  medicine: MEDICINE,
  batch_number: 'LOT-777',
  manufactured_on: '2026-01-01',
  expires_on: '2027-01-15',
  days_to_expiry: 39,
  on_hand_quantity: 500,
  reserved_quantity: 100,
  available_quantity: 400,
  status: 'available',
  is_usable: true,
  is_expired: false,
  storage_condition_status: null,
  source_reference: null,
};

afterEach(() => vi.unstubAllGlobals());

function page<T>(items: T[]) {
  return { items, total: items.length, page: 1, page_size: 25 };
}

function inventoryFetch(batches: BatchRow[]) {
  return vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.startsWith('/api/v1/facilities'))
      return Promise.resolve(jsonResponse(page([asFacilitySummary(FACILITY)])));
    if (url.startsWith('/api/v1/medicines')) {
      return Promise.resolve(
        jsonResponse(
          page([
            { ...MEDICINE, active_ingredient: 'Amoxicillin', units_per_pack: 10, is_active: true },
          ]),
        ),
      );
    }
    return Promise.resolve(jsonResponse(page(batches)));
  });
}

describe('InventoryPage', () => {
  it('falls back safely for invalid URL filters and numeric parameters', async () => {
    const fetchMock = inventoryFetch([BATCH]);
    vi.stubGlobal('fetch', fetchMock);
    const router = createMemoryRouter([{ path: '/inventory', element: <InventoryPage /> }], {
      initialEntries: [
        '/inventory?status=not-a-real-status&sort=not-a-real-sort&expiring_within_days=30.5&page=2.5',
      ],
    });
    render(
      <QueryClientProvider
        client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
      >
        <RouterProvider router={router} />
      </QueryClientProvider>,
    );

    await screen.findByRole('link', { name: 'LOT-777' });
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/inventory?sort=expires_on&page=1&page_size=25',
      expect.anything(),
    );
    expect(screen.getByLabelText('Status')).toHaveValue('');
    expect(screen.getByLabelText('Expiring within')).toHaveValue('');
    expect(screen.getByLabelText('Sort by')).toHaveValue('expires_on');
  });

  it('preserves valid backend expiry-day values outside the select presets', async () => {
    const fetchMock = inventoryFetch([BATCH]);
    vi.stubGlobal('fetch', fetchMock);
    const router = createMemoryRouter([{ path: '/inventory', element: <InventoryPage /> }], {
      initialEntries: ['/inventory?expiring_within_days=10'],
    });
    render(
      <QueryClientProvider
        client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
      >
        <RouterProvider router={router} />
      </QueryClientProvider>,
    );

    await screen.findByRole('link', { name: 'LOT-777' });
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/inventory?expiring_within_days=10&sort=expires_on&page=1&page_size=25',
      expect.anything(),
    );
  });

  it('renders batches and updates the request on filter and sort changes', async () => {
    const fetchMock = inventoryFetch([BATCH]);
    vi.stubGlobal('fetch', fetchMock);
    renderWithProviders(<InventoryPage />, '/inventory');

    const link = await screen.findByRole('link', { name: 'LOT-777' });
    expect(link).toHaveAttribute('href', '/inventory/batches/b1');
    const row = link.closest('tr') as HTMLElement;
    expect(within(row).getByText('in 39 d')).toBeInTheDocument();
    expect(within(row).getByText('Available')).toBeInTheDocument();
    expect(within(row).getByText('Usable')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/inventory?sort=expires_on&page=1&page_size=25',
      expect.anything(),
    );
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/facilities?page_size=100', expect.anything());
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/medicines?page_size=100', expect.anything());

    await userEvent.selectOptions(screen.getByLabelText('Sort by'), '-on_hand_quantity');
    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/v1/inventory?sort=-on_hand_quantity&page=1&page_size=25',
        expect.anything(),
      ),
    );
    await userEvent.selectOptions(screen.getByLabelText('Expiring within'), '30');
    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/v1/inventory?expiring_within_days=30&sort=-on_hand_quantity&page=1&page_size=25',
        expect.anything(),
      ),
    );
  });

  it('Details opens a left drawer for the right batch and Escape closes it', async () => {
    const other: BatchRow = { ...BATCH, id: 'b2', batch_number: 'LOT-888' };
    const base = inventoryFetch([BATCH, other]);
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.startsWith('/api/v1/inventory/batches/b2')) {
        return Promise.resolve(
          jsonResponse({ ...other, fefo_position: 2, reservations: [], movements: [] }),
        );
      }
      return base(input);
    });
    vi.stubGlobal('fetch', fetchMock);
    renderWithProviders(<InventoryPage />, '/inventory');
    const buttons = await screen.findAllByRole('button', { name: /Details/ });
    expect(buttons).toHaveLength(2);
    await userEvent.click(buttons[1]!);
    const dialog = await screen.findByRole('dialog', { name: 'Batch LOT-888' });
    expect(dialog.className).toContain('left-0');
    expect(
      (await within(dialog).findAllByText('Not recorded', { selector: 'dd' }))[0],
    ).toBeInTheDocument();
    expect(within(dialog).getByText('Position 2')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/inventory/batches/b2', expect.anything());
    expect(within(dialog).getByRole('link', { name: 'Open full batch page' })).toHaveAttribute(
      'href',
      '/inventory/batches/b2',
    );
    await userEvent.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('shows the empty state', async () => {
    vi.stubGlobal('fetch', inventoryFetch([]));
    renderWithProviders(<InventoryPage />, '/inventory');
    expect(await screen.findByText('No batches match these filters.')).toBeInTheDocument();
  });
});

describe('BatchDetailPage', () => {
  it('renders reservations and movements', async () => {
    const detail: BatchDetail = {
      ...BATCH,
      fefo_position: 1,
      reservations: [
        {
          id: 'r1',
          transfer_proposal_id: 'p1',
          proposal_code: 'TP-0001',
          quantity: 100,
          status: 'active',
          created_at: '2026-12-01T09:30:00Z',
          released_at: null,
        },
      ],
      movements: [
        {
          id: 'mv1',
          movement_type: 'consumption',
          quantity_delta: -25,
          reference_type: null,
          reference_id: null,
          business_date: '2026-12-06',
          created_at: '2026-12-06T10:00:00Z',
          actor_label: null,
        },
      ],
    };
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(jsonResponse(detail))),
    );
    renderWithProviders(<BatchDetailPage />, '/inventory/batches/:batchId');

    expect(await screen.findByRole('heading', { name: 'Batch LOT-777' })).toBeInTheDocument();
    expect(screen.getByText('TP-0001')).toBeInTheDocument();
    expect(screen.getByText('Consumption')).toBeInTheDocument();
    expect(screen.getByText('-25')).toBeInTheDocument();
    expect(screen.getByText('Position 1')).toBeInTheDocument();
  });

  it('shows empty states for no reservations or movements', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        Promise.resolve(
          jsonResponse({ ...BATCH, fefo_position: null, reservations: [], movements: [] }),
        ),
      ),
    );
    renderWithProviders(<BatchDetailPage />, '/inventory/batches/:batchId');
    expect(await screen.findByText('No reservations on this batch.')).toBeInTheDocument();
    expect(screen.getByText('No stock movements recorded for this batch.')).toBeInTheDocument();
  });

  it('shows the 404 state', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        Promise.resolve(
          jsonResponse(
            { error: { code: 'NOT_FOUND', message: 'No such batch', details: {} } },
            404,
          ),
        ),
      ),
    );
    renderWithProviders(<BatchDetailPage />, '/inventory/batches/:batchId');
    const alert = await screen.findByRole('alert');
    expect(within(alert).getByText('This batch could not be found.')).toBeInTheDocument();
  });
});
