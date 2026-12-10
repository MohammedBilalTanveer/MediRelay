import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { jsonResponse, renderWithProviders } from '../../test/render';
import type { ExpiryRiskRow } from '../../types/api';
import { ExpiryPage } from './ExpiryPage';
import { EXPIRY, analyticsPage, stubApi, urls } from '../../test/fixtures/analytics';

afterEach(() => vi.unstubAllGlobals());

describe('ExpiryPage', () => {
  it('shows the API recommended action and offers the recipient search only when movable', async () => {
    const base = stubApi();
    const nearExpiry: ExpiryRiskRow = {
      ...EXPIRY,
      batch_id: 'b2',
      batch_number: 'LOT-888',
      days_to_expiry: 5,
      recommended_action: 'prepare_write_off',
    };
    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL) =>
        String(input).startsWith('/api/v1/expiry/risks')
          ? Promise.resolve(jsonResponse(analyticsPage([EXPIRY, nearExpiry])))
          : base(input),
      ),
    );
    renderWithProviders(<ExpiryPage />);
    const table = await screen.findByRole('table', { name: 'Expiry risks' });
    expect(within(table).getByRole('columnheader', { name: 'Recommended action' })).toBeVisible();
    const [, movable, nearRow] = within(table).getAllByRole('row');
    expect(within(movable!).getByText('Find a recipient')).toBeInTheDocument();
    expect(
      within(movable!).getByRole('link', { name: /Who can use this batch\? Batch LOT-777/ }),
    ).toHaveAttribute('href', '/redistribution/batch/b1');
    expect(within(nearRow!).getByText('Prepare write-off')).toBeInTheDocument();
    expect(within(nearRow!).queryByRole('link', { name: /Who can use this batch/ })).toBeNull();
  });

  it('requests the selected window and demand data-quality filter', async () => {
    const fetchMock = stubApi();
    renderWithProviders(<ExpiryPage />);
    await screen.findByRole('link', { name: 'LOT-777' });
    expect(urls(fetchMock).some((u) => u.includes('window_days=90'))).toBe(true);
    await userEvent.selectOptions(screen.getByLabelText('Expiry window'), '30');
    await waitFor(() =>
      expect(urls(fetchMock).some((u) => u.includes('window_days=30'))).toBe(true),
    );
    await userEvent.selectOptions(screen.getByLabelText('Demand data quality'), 'insufficient');
    await waitFor(() =>
      expect(
        urls(fetchMock).some(
          (u) => u.includes('window_days=30') && u.includes('data_quality_status=insufficient'),
        ),
      ).toBe(true),
    );
  });
});
