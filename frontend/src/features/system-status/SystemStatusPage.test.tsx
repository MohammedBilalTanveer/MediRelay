import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import { jsonResponse, renderWithProviders } from '../../test/render';
import type { HealthResponse, MetaResponse } from '../../types/api';
import { SystemStatusPage } from './SystemStatusPage';

const META: MetaResponse = {
  app_name: 'MediRelay Sentinel',
  version: '0.1.0',
  demo_mode: true,
  app_mode: 'demo',
  app_data_mode: 'synthetic',
  demo_actions_enabled: true,
  business_date: '2026-12-07',
  business_date_fixed: true,
  ai_provider_status: 'not_configured',
  supported_scenario_types: [],
  algorithm_versions: {},
  data_notice: 'All facilities, medicines, routes, suppliers and records are synthetic.',
};

function mockApi(health: { body: HealthResponse; status: number } | 'network-error') {
  const fetchMock = vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    if (url === '/health') {
      if (health === 'network-error') return Promise.reject(new TypeError('Failed to fetch'));
      return Promise.resolve(jsonResponse(health.body, health.status));
    }
    if (url === '/api/v1/meta') return Promise.resolve(jsonResponse(META));
    return Promise.resolve(
      jsonResponse({ error: { code: 'NOT_FOUND', message: 'x', details: {} } }, 404),
    );
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

describe('SystemStatusPage', () => {
  it('shows a loading state, then backend values from the API', async () => {
    mockApi({ body: { status: 'ok', database: 'ok' }, status: 200 });
    renderWithProviders(<SystemStatusPage />);

    expect(screen.getByText('Checking services…')).toBeInTheDocument();
    const services = await screen.findByRole('region', { name: 'Services' });
    expect(await within(services).findByText('Operational')).toBeInTheDocument();
    expect(within(services).getByText('Connected')).toBeInTheDocument();

    const environment = screen.getByRole('region', { name: 'Environment' });
    expect(await within(environment).findByText('7 Dec 2026')).toBeInTheDocument();
    expect(within(environment).getByText('Demo')).toBeInTheDocument();
    expect(within(environment).getByText('Not configured (fallback mode)')).toBeInTheDocument();
    expect(screen.getByText(/are synthetic/)).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 1, name: 'System Status' })).toBeInTheDocument();
  });

  it('shows the database as unavailable when /health returns 503', async () => {
    mockApi({ body: { status: 'degraded', database: 'unavailable' }, status: 503 });
    renderWithProviders(<SystemStatusPage />);

    const services = await screen.findByRole('region', { name: 'Services' });
    expect(await within(services).findByText('Unavailable')).toBeInTheDocument();
  });

  it('shows an error state with a keyboard-operable retry when the API is unreachable', async () => {
    const fetchMock = mockApi('network-error');
    renderWithProviders(<SystemStatusPage />);

    const alert = await screen.findByRole('alert');
    expect(within(alert).getByText('API unreachable')).toBeInTheDocument();
    expect(within(alert).getByText('Unable to reach the MediRelay API.')).toBeInTheDocument();

    const healthCallsBefore = fetchMock.mock.calls.filter(
      ([url]) => String(url) === '/health',
    ).length;
    const retry = within(alert).getByRole('button', { name: 'Retry' });
    retry.focus();
    await userEvent.keyboard('{Enter}');
    await vi.waitFor(() => {
      const after = fetchMock.mock.calls.filter(([url]) => String(url) === '/health').length;
      expect(after).toBeGreaterThan(healthCallsBefore);
    });
  });
});
