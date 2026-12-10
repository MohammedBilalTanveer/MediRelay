import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { jsonResponse } from '../../test/render';
import type { FacilityRef, RiskCounts } from '../../types/api';
import { DigitalTwinPage } from './DigitalTwinPage';
import { isWebGLAvailable } from './webgl';
import type { NetworkOverview } from './types';

afterEach(() => vi.unstubAllGlobals());

const zero: RiskCounts = { critical: 0, high: 0, medium: 0, low: 0, unknown: 0 };
const fac = (id: string, name: string, extra: Partial<FacilityRef> = {}): FacilityRef => ({
  id,
  code: `NV-${id.toUpperCase()}`,
  name,
  facility_type: 'district_hospital',
  status: 'active',
  ...extra,
});

const DATA: NetworkOverview = {
  meta: {
    as_of: '2026-12-07',
    algorithm_version: 'forecast-baseline-1.0.0',
    policy: {},
    assumptions: [],
    limitations: ['All facilities are synthetic.'],
    warnings: [],
    reason_codes: [],
  },
  coordinate_system: 'schematic_normalised',
  location_is_synthetic: true,
  nodes: [
    {
      facility: fac('a', 'Alpha Hospital', { facility_type: 'regional_hospital' }),
      layout: { x: 0.2, y: 0.3 },
      latitude: 0.4,
      longitude: 3.3,
      has_cold_chain_storage: true,
      risk_counts: { ...zero, critical: 2, low: 5 },
      expiry_at_risk_batches: 3,
      surplus_medicine_count: 4,
    },
    {
      facility: fac('b', 'Beta Clinic', {
        status: 'temporarily_closed',
        facility_type: 'primary_clinic',
      }),
      layout: { x: 0.8, y: 0.7 },
      latitude: 0.2,
      longitude: 3.1,
      has_cold_chain_storage: false,
      risk_counts: { ...zero, low: 3 },
      expiry_at_risk_batches: 0,
      surplus_medicine_count: 0,
    },
  ],
  edges: [
    {
      route_id: 'r1',
      from_facility_id: 'a',
      to_facility_id: 'b',
      transit_days: 2,
      distance_km: 40,
      cold_chain_capable: false,
      status: 'available',
      is_synthetic: true,
    },
    {
      route_id: 'r2',
      from_facility_id: 'b',
      to_facility_id: 'a',
      transit_days: 2,
      distance_km: 40,
      cold_chain_capable: false,
      status: 'unavailable',
      is_synthetic: true,
    },
  ],
  transfers: [
    {
      transfer_id: 't1',
      proposal_code: 'TRF-2026-0001',
      donor_facility_id: 'a',
      recipient_facility_id: 'b',
      status: 'dispatched_simulated',
      quantity: 120,
      medicine: {
        id: 'm1',
        code: 'AMX-500-CAP',
        name: 'Amoxicillin 500 mg capsule',
        strength: '500 mg',
        dosage_form: 'capsule',
        route: 'oral',
        base_unit: 'capsule',
        storage_requirement: 'room_temperature',
      },
    },
  ],
};

function renderPage() {
  vi.stubGlobal(
    'fetch',
    vi.fn(() => Promise.resolve(jsonResponse(DATA))),
  );
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const router = createMemoryRouter([{ path: '/digital-twin', element: <DigitalTwinPage /> }], {
    initialEntries: ['/digital-twin'],
  });
  return render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

describe('DigitalTwinPage', () => {
  it('detects missing WebGL in jsdom and falls back to the 2D map', async () => {
    expect(isWebGLAvailable()).toBe(false);
    renderPage();
    expect(await screen.findByText(/3D view unavailable/i)).toBeInTheDocument();
    expect(await screen.findByRole('button', { name: '3D twin' })).toBeDisabled();
    expect(screen.getByRole('button', { name: '2D map' })).toHaveAttribute('aria-pressed', 'true');
    expect(await screen.findByRole('group', { name: /schematic 2d map/i })).toBeInTheDocument();
  });

  it('shows health from backend counts and lets keyboard users select a facility', async () => {
    const user = userEvent.setup();
    renderPage();
    const node = await screen.findByRole('button', {
      name: 'NV-A Critical stockout risk — Alpha Hospital, Regional hospital',
    });
    expect(
      screen.getByRole('button', { name: /^NV-B Temporarily closed \/ inactive — Beta Clinic/ }),
    ).toBeInTheDocument();
    node.focus();
    await user.keyboard('{Enter}');
    const panel = await screen.findByRole('region', { name: 'Alpha Hospital' });
    expect(within(panel).getByText('TRF-2026-0001')).toHaveAttribute('href', '/transfers/t1');
    expect(within(panel).getByText(/In transit \(simulated dispatch\)/)).toBeInTheDocument();
    expect(within(panel).getByRole('link', { name: 'Facility details' })).toHaveAttribute(
      'href',
      '/facilities/a',
    );
    await user.click(within(panel).getByRole('button', { name: 'Close' }));
    expect(screen.queryByRole('region', { name: 'Alpha Hospital' })).not.toBeInTheDocument();
  });

  it('offers a table alternative whose rows select facilities', async () => {
    const user = userEvent.setup();
    renderPage();
    expect(await screen.findByRole('columnheader', { name: 'Critical' })).toBeInTheDocument();
    await user.click(await screen.findByRole('button', { name: 'Beta Clinic' }));
    expect(screen.getByRole('region', { name: 'Beta Clinic' })).toBeInTheDocument();
    expect(screen.getByText('Unavailable')).toBeInTheDocument();
  });
});
