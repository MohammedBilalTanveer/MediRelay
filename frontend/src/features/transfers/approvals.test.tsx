import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { jsonResponse } from '../../test/render';
import { ProposalsPage } from '../procurement/ProposalsPage';
import { TransfersPage } from './TransfersPage';

afterEach(() => vi.unstubAllGlobals());

const EMPTY = { items: [], total: 0, page: 1, page_size: 25 };

describe('Approvals tabs', () => {
  it('link the two list pages and mark the active tab', async () => {
    const user = userEvent.setup();
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(jsonResponse(EMPTY))),
    );
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <RouterProvider
          router={createMemoryRouter(
            [
              { path: '/transfers', element: <TransfersPage /> },
              { path: '/procurement/proposals', element: <ProposalsPage /> },
            ],
            { initialEntries: ['/transfers'] },
          )}
        />
      </QueryClientProvider>,
    );
    expect(await screen.findByRole('heading', { level: 1, name: 'Approvals' })).toBeInTheDocument();
    const transfers = screen.getByRole('link', { name: 'Transfers' });
    const procurement = screen.getByRole('link', { name: 'Procurement' });
    expect(transfers).toHaveAttribute('aria-current', 'page');
    expect(procurement).not.toHaveAttribute('aria-current');
    await user.click(procurement);
    expect(await screen.findByRole('heading', { level: 1, name: 'Approvals' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Procurement' })).toHaveAttribute(
      'aria-current',
      'page',
    );
    expect(screen.getByRole('link', { name: 'Transfers' })).toHaveAttribute('href', '/transfers');
  });
});
