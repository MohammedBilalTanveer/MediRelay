import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { jsonResponse } from '../../test/render';
import { AppShell, SIDEBAR_STORAGE_KEY } from './AppShell';
import { activeNavItem, NAV_GROUPS, NAV_ITEMS } from './navItems';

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
    expect(within(nav).getByRole('link', { name: 'Demand Anomalies' })).toHaveAttribute(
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

  it('labels navigation groups and shows the pending approvals count', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL) =>
        Promise.resolve(
          String(input).startsWith('/api/v1/dashboard')
            ? jsonResponse({
                kpis: { pending_transfer_approvals: 2, pending_procurement_approvals: 1 },
              })
            : jsonResponse({ business_date: '2026-12-07', business_date_fixed: true }),
        ),
      ),
    );
    renderShell('/system');
    const nav = screen.getByRole('navigation', { name: 'Primary' });
    expect(within(nav).getByRole('list', { name: 'Actions' })).toBeInTheDocument();
    expect(await within(nav).findByRole('link', { name: 'Approvals, 3 pending' })).toHaveAttribute(
      'href',
      '/transfers',
    );
    expect(screen.getByRole('link', { name: 'System Status' })).toHaveAttribute(
      'aria-current',
      'page',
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
  it('groups the sidebar exactly as the upgrade plan specifies', () => {
    expect(NAV_GROUPS.map((g) => [g.label, g.items.map((i) => i.label)])).toEqual([
      ['Monitor', ['Overview', 'Facilities', 'Inventory']],
      [
        'Intelligence',
        [
          'Stockout Forecasts',
          'Forecast Accuracy',
          'Demand Anomalies',
          'Expiry Intelligence',
          'Resource Equity',
        ],
      ],
      ['Actions', ['Redistribution', 'Procurement', 'Approvals']],
      ['Simulation', ['Digital Twin', 'Crisis Lab']],
      ['Assist', ['AI Copilot']],
      ['Governance', ['Audit Trail']],
    ]);
    expect(NAV_ITEMS.at(-1)).toMatchObject({ to: '/system', label: 'System Status' });
  });

  it('keeps every existing route path', () => {
    expect(NAV_ITEMS.map((i) => i.to).sort()).toEqual(
      [
        '/overview',
        '/facilities',
        '/inventory',
        '/forecasts',
        '/forecasts/accuracy',
        '/anomalies',
        '/expiry',
        '/equity',
        '/redistribution',
        '/procurement',
        '/transfers',
        '/digital-twin',
        '/simulations',
        '/copilot',
        '/activity',
        '/system',
      ].sort(),
    );
  });

  it('does not highlight Stockout Forecasts for /forecasts/accuracy', () => {
    expect(activeNavItem(NAV_ITEMS, '/forecasts/accuracy')?.label).toBe('Forecast Accuracy');
    expect(activeNavItem(NAV_ITEMS, '/forecasts/f1/m1')?.label).toBe('Stockout Forecasts');
    expect(activeNavItem(NAV_ITEMS, '/forecasts')?.label).toBe('Stockout Forecasts');
  });
});
