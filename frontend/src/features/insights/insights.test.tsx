import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { renderWithProviders } from '../../test/render';
import type { BacktestResponse, EquityResponse } from '../../types/api';
import { AnomaliesPage } from '../anomalies/AnomaliesPage';
import { BacktestPage } from '../backtest/BacktestPage';
import { EquityPage } from '../equity/EquityPage';
import {
  ANOMALY,
  FACILITY,
  FACILITY_2,
  LISTS,
  MEDICINE,
  META,
  page,
  stubApi,
  urls,
} from '../../test/fixtures/insights';

afterEach(() => vi.unstubAllGlobals());

describe('AnomaliesPage', () => {
  it('renders rows, spike/drop text badges, null dates and meta notes', async () => {
    stubApi({
      ...LISTS,
      '/api/v1/anomalies': page([
        ANOMALY,
        { ...ANOMALY, date: '2026-12-02', robust_z: -4.5, deviation_pct: null },
      ]),
    });
    renderWithProviders(<AnomaliesPage />, '/anomalies');
    const table = await screen.findByRole('table', { name: 'Consumption anomalies' });
    const rows = within(table).getAllByRole('row');
    expect(rows).toHaveLength(3);
    expect(within(rows[1]!).getByText('Spike')).toBeInTheDocument();
    expect(within(rows[1]!).getByText('200.0%')).toBeInTheDocument();
    expect(within(rows[1]!).getByText('10.12')).toBeInTheDocument();
    expect(within(rows[2]!).getByText('Drop')).toBeInTheDocument();
    // deviation % null and stockout-without-anomalies null both render a dash
    expect(within(rows[2]!).getAllByText('—').length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText(/no clinical inference/)).toBeInTheDocument();
    expect(screen.getByText('Robust z uses the median absolute deviation.')).toBeInTheDocument();
    expect(screen.getByText('Synthetic data only.')).toBeInTheDocument();
  });

  it('builds the query string from filters and paginates', async () => {
    const user = userEvent.setup();
    const mock = stubApi({
      ...LISTS,
      '/api/v1/anomalies': page([ANOMALY], { total: 60 }),
    });
    renderWithProviders(<AnomaliesPage />, '/anomalies');
    await screen.findByRole('table', { name: 'Consumption anomalies' });
    await screen.findByRole('option', { name: 'Southside Clinic' });
    await user.selectOptions(screen.getByLabelText('Facility'), 'f1');
    await screen.findByRole('option', { name: 'Amoxicillin 500 mg' });
    await user.selectOptions(screen.getByLabelText('Medicine'), 'm1');
    await waitFor(() =>
      expect(urls(mock)).toContain(
        '/api/v1/anomalies?facility_id=f1&medicine_id=m1&page=1&page_size=25',
      ),
    );
    await user.click(screen.getByRole('button', { name: 'Next' }));
    await waitFor(() =>
      expect(urls(mock)).toContain(
        '/api/v1/anomalies?facility_id=f1&medicine_id=m1&page=2&page_size=25',
      ),
    );
  });

  it('shows an empty state', async () => {
    stubApi({ ...LISTS, '/api/v1/anomalies': page([]) });
    renderWithProviders(<AnomaliesPage />, '/anomalies');
    expect(await screen.findByText('No anomalies match these filters.')).toBeInTheDocument();
  });
});

const BACKTEST: BacktestResponse = {
  meta: META,
  origins: ['2026-11-20', '2026-11-27'],
  horizon_days: 7,
  excluded_pairs: 3,
  methods: [
    { method: 'weighted_30_7', mae: 4.5, wape: 12.34, evaluated_points: 100 },
    { method: 'adc_30_only', mae: 5.1, wape: 14, evaluated_points: 100 },
    { method: 'adc_7_only', mae: null, wape: null, evaluated_points: 0 },
  ],
  pairs: [
    { facility: FACILITY, medicine: MEDICINE, mae: 3, wape: null, evaluated_points: 14 },
    { facility: FACILITY_2, medicine: MEDICINE, mae: 2, wape: 9.5, evaluated_points: 14 },
  ],
  total: 2,
  page: 1,
  page_size: 25,
};

describe('BacktestPage', () => {
  it('shows method cards, caption, excluded-pairs warning and pairs in API order', async () => {
    stubApi({ ...LISTS, '/api/v1/forecasts/backtest': BACKTEST });
    renderWithProviders(<BacktestPage />, '/forecasts/accuracy');
    const wcard = await screen.findByRole('article', { name: /Weighted 30\/7-day/ });
    expect(within(wcard).getByText('12.34%')).toBeInTheDocument();
    expect(within(wcard).getByText('100')).toBeInTheDocument();
    const nullCard = screen.getByRole('article', { name: '7-day average only' });
    expect(within(nullCard).getAllByText('—')).toHaveLength(2);
    expect(screen.getByText(/2 forecast origins/)).toHaveTextContent('7-day horizon');
    expect(screen.getByText(/3 facility-medicine pairs/)).toBeInTheDocument();
    expect(screen.getByText(/synthetic consumption history/)).toBeInTheDocument();
    const table = screen.getByRole('table', { name: /Per-pair accuracy/ });
    const rows = within(table).getAllByRole('row');
    expect(rows[1]).toHaveTextContent('Northgate District Hospital');
    expect(rows[1]).toHaveTextContent('—');
    expect(rows[2]).toHaveTextContent('9.50%');
  });

  it('does not show the excluded-pairs warning when none are excluded', async () => {
    stubApi({ ...LISTS, '/api/v1/forecasts/backtest': { ...BACKTEST, excluded_pairs: 0 } });
    renderWithProviders(<BacktestPage />, '/forecasts/accuracy');
    await screen.findByRole('article', { name: /Weighted 30\/7-day/ });
    expect(screen.queryByText('Excluded pairs')).not.toBeInTheDocument();
  });

  it('filters by facility via query string', async () => {
    const user = userEvent.setup();
    const mock = stubApi({ ...LISTS, '/api/v1/forecasts/backtest': BACKTEST });
    renderWithProviders(<BacktestPage />, '/forecasts/accuracy');
    await screen.findByRole('option', { name: 'Southside Clinic' });
    await user.selectOptions(screen.getByLabelText('Facility'), 'f2');
    await waitFor(() =>
      expect(urls(mock)).toContain('/api/v1/forecasts/backtest?facility_id=f2&page=1&page_size=25'),
    );
  });
});

const EQUITY: EquityResponse = {
  meta: META,
  lookback_days: 30,
  facilities: [
    {
      facility: FACILITY,
      region: 'north',
      priority_tier: 1,
      critical_pairs: 3,
      high_pairs: 1,
      share_of_network_critical_high_pct: 60,
      transfers_received: 0,
      transfers_sent: 2,
      inbound_pending: 1,
      underserved: true,
      reason_codes: ['UNDERSERVED_FACILITY'],
    },
    {
      facility: FACILITY_2,
      region: 'south',
      priority_tier: 2,
      critical_pairs: 0,
      high_pairs: 2,
      share_of_network_critical_high_pct: 40,
      transfers_received: 4,
      transfers_sent: 0,
      inbound_pending: 0,
      underserved: false,
      reason_codes: [],
    },
  ],
};

describe('EquityPage', () => {
  it('renders the diagnostic note, table, underserved badge with reason and a chart table toggle', async () => {
    const user = userEvent.setup();
    const mock = stubApi({ '/api/v1/network/equity': EQUITY });
    renderWithProviders(<EquityPage />, '/equity');
    const table = await screen.findByRole('table', { name: 'Resource equity per facility' });
    expect(screen.getByText(/never changes recommendations/)).toBeInTheDocument();
    const rows = within(table).getAllByRole('row');
    expect(within(rows[1]!).getByText('Underserved')).toBeInTheDocument();
    expect(within(rows[1]!).getByText(/received no transfers/)).toBeInTheDocument();
    expect(within(rows[1]!).getByText('Tier 1')).toBeInTheDocument();
    expect(within(rows[2]!).queryByText('Underserved')).not.toBeInTheDocument();
    expect(urls(mock)).toContain('/api/v1/network/equity?lookback_days=30');

    expect(
      screen.queryByRole('table', { name: 'Share of network critical and high pairs' }),
    ).toBeNull();
    await user.click(screen.getByRole('button', { name: 'Show as table' }));
    expect(
      screen.getByRole('table', { name: 'Share of network critical and high pairs' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Show as chart' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
  });

  it('sends the selected lookback window', async () => {
    const user = userEvent.setup();
    const mock = stubApi({ '/api/v1/network/equity': EQUITY });
    renderWithProviders(<EquityPage />, '/equity');
    await user.selectOptions(await screen.findByLabelText('Lookback window'), '90');
    await waitFor(() => expect(urls(mock)).toContain('/api/v1/network/equity?lookback_days=90'));
  });
});
