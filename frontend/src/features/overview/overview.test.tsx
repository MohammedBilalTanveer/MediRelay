import { render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '../../app/AuthProvider';
import { routes } from '../../app/router';
import { jsonResponse, renderWithProviders } from '../../test/render';
import type { StockoutRiskRow } from '../../types/api';
import { OverviewPage } from './OverviewPage';
import { ROW, SUMMARY, stubApi, urls } from '../../test/fixtures/analytics';

afterEach(() => vi.unstubAllGlobals());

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
