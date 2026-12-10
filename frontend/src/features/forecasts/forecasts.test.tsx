import { render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { renderWithProviders } from '../../test/render';
import { StockoutDetailPage } from './StockoutDetailPage';
import { StockoutForecastsPage } from './StockoutForecastsPage';
import { DETAIL, stubApi, urls } from '../../test/fixtures/analytics';

afterEach(() => vi.unstubAllGlobals());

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
