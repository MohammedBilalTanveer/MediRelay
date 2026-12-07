import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { jsonResponse } from '../../test/render';
import { AppShell, SIDEBAR_STORAGE_KEY } from './AppShell';
import { activeNavItem, NAV_ITEMS } from './navItems';

beforeEach(() => {
  window.localStorage.clear();
  vi.stubGlobal(
    'fetch',
    vi.fn(() =>
      Promise.resolve(jsonResponse({ business_date: '2026-12-07', business_date_fixed: true })),
    ),
  );
});
afterEach(() => vi.unstubAllGlobals());

function renderShell(path = '/overview') {
  const router = createMemoryRouter(
    [{ path: '/', element: <AppShell />, children: [{ path: '*', element: <p>page body</p> }] }],
    { initialEntries: [path] },
  );
  return render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

describe('AppShell', () => {
  it('shows the persistent synthetic-data notice, demo badge and page context', async () => {
    renderShell('/anomalies');
    expect(
      screen.getByText('Synthetic demo environment — no real hospital data or shipments'),
    ).toBeInTheDocument();
    expect(screen.getByText('DEMO MODE · SYNTHETIC DATA')).toBeInTheDocument();
    expect(await screen.findByText('7 Dec 2026')).toBeInTheDocument();
    const nav = screen.getByRole('navigation', { name: 'Primary' });
    expect(within(nav).getByRole('link', { name: 'Anomalies' })).toHaveAttribute(
      'aria-current',
      'page',
    );
  });

  it('collapses the sidebar, exposes aria-expanded, and persists the choice', async () => {
    const user = userEvent.setup();
    const { unmount } = renderShell();
    const toggle = screen.getByRole('button', { name: 'Collapse sidebar' });
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    await user.click(toggle);
    const expand = screen.getByRole('button', { name: 'Expand sidebar' });
    expect(expand).toHaveAttribute('aria-expanded', 'false');
    expect(window.localStorage.getItem(SIDEBAR_STORAGE_KEY)).toBe('true');
    // collapsed links keep accessible names and get tooltips
    const link = within(screen.getByRole('navigation', { name: 'Primary' })).getByRole('link', {
      name: 'Facilities',
    });
    expect(link).toHaveAttribute('title', 'Facilities');
    unmount();

    renderShell();
    expect(screen.getByRole('button', { name: 'Expand sidebar' })).toHaveAttribute(
      'aria-expanded',
      'false',
    );
  });

  it('opens and closes the off-canvas drawer on small screens', async () => {
    const user = userEvent.setup();
    renderShell();
    const open = screen.getByRole('button', { name: 'Open navigation' });
    expect(open).toHaveAttribute('aria-expanded', 'false');
    await user.click(open);
    expect(open).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByTestId('drawer-backdrop')).toBeInTheDocument();
    await user.keyboard('{Escape}');
    expect(open).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByTestId('drawer-backdrop')).not.toBeInTheDocument();
  });
});

describe('navItems', () => {
  it('lists the Digital Twin right after Overview', () => {
    expect(NAV_ITEMS[1]).toMatchObject({ to: '/digital-twin', label: 'Digital Twin' });
  });

  it('includes the new analytics pages', () => {
    const paths = NAV_ITEMS.map((i) => i.to);
    expect(paths).toEqual(expect.arrayContaining(['/anomalies', '/forecasts/accuracy', '/equity']));
  });

  it('does not highlight Stockout Forecasts for /forecasts/accuracy', () => {
    expect(activeNavItem(NAV_ITEMS, '/forecasts/accuracy')?.label).toBe('Forecast accuracy');
    expect(activeNavItem(NAV_ITEMS, '/forecasts/f1/m1')?.label).toBe('Stockout Forecasts');
    expect(activeNavItem(NAV_ITEMS, '/forecasts')?.label).toBe('Stockout Forecasts');
  });
});
