import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { jsonResponse } from '../../test/render';
import type { DashboardSummary, MetaResponse } from '../../types/api';
import { AppShell, SIDEBAR_STORAGE_KEY } from './AppShell';
import { activeNavItem, NAV_GROUPS, NAV_ITEMS } from './navItems';

const META: MetaResponse = {
  app_name: 'MediRelay Sentinel',
  version: '1',
  demo_mode: true,
  app_mode: 'demo',
  app_data_mode: 'synthetic',
  demo_actions_enabled: true,
  business_date: '2026-12-07',
  business_date_fixed: true,
  ai_provider_status: 'not_configured',
  supported_scenario_types: [],
  algorithm_versions: {},
  data_notice: 'Synthetic data only.',
};

function dashboardSummary(pendingApprovals: number): DashboardSummary {
  return {
    meta: {
      as_of: '2026-12-07',
      algorithm_version: 'dashboard-1.0.0',
      policy: {},
      assumptions: [],
      limitations: [],
      warnings: [],
      reason_codes: [],
    },
    kpis: {
      facilities_monitored: 0,
      medicines_tracked: 0,
      stockout_risk_counts: { critical: 0, high: 0, medium: 0, low: 0, unknown: 0 },
      expiry_at_risk_batches: 0,
      pending_transfer_approvals: 0,
      pending_procurement_approvals: 0,
      pending_approvals: pendingApprovals,
      transfers_in_transit: 0,
      window_days: 30,
      approved_transfers_in_window: 0,
      demand_anomalies_in_window: 0,
      procurement_actions: 0,
    },
    critical_items: [],
    facility_health: [],
    upcoming_expiry: [],
    recent_activity: [],
  };
}

beforeEach(() => {
  window.localStorage.clear();
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL) =>
      Promise.resolve(
        String(input).startsWith('/api/v1/dashboard')
          ? jsonResponse(dashboardSummary(0))
          : jsonResponse(META),
      ),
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
            ? jsonResponse(dashboardSummary(3))
            : jsonResponse(META),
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
