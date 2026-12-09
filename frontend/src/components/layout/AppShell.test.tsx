import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider, useLocation } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { jsonResponse } from '../../test/render';
import type { AuthMeResponse, DashboardSummary, MetaResponse } from '../../types/api';
import { AuthContext } from '../../app/AuthContext';
import { logout } from '../../lib/api/auth';
import { AppShell, SIDEBAR_STORAGE_KEY } from './AppShell';
import { activeNavItem, NAV_GROUPS, NAV_ITEMS } from './navItems';

vi.mock('../../lib/api/auth', () => ({ logout: vi.fn() }));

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
let currentMeta = META;
const AUTH: AuthMeResponse = {
  user: {
    id: 'test-user',
    email: 'operator@example.org',
    display_name: 'Test Operator',
    status: 'active',
    must_change_password: false,
    organization_ids: [],
    facility_ids: [],
    roles: ['system_admin'],
    permissions: [
      'dashboard.read_network',
      'facility.read',
      'inventory.read',
      'forecast.read',
      'expiry.read',
      'redistribution.recommend',
      'procurement.recommendation.read',
      'transfer.proposal.read',
      'simulation.read',
      'audit.read',
      'user.role.assign',
    ],
  },
  csrf_token: 'csrf-token',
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
  currentMeta = META;
  vi.mocked(logout).mockResolvedValue(undefined);
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL) =>
      Promise.resolve(
        String(input).startsWith('/api/v1/dashboard')
          ? jsonResponse(dashboardSummary(0))
          : jsonResponse(currentMeta),
      ),
    ),
  );
});
afterEach(() => vi.unstubAllGlobals());

function CurrentPath() {
  const { pathname } = useLocation();
  return <output aria-label="Current path">{pathname}</output>;
}

function renderShell(path = '/overview', permissions = AUTH.user.permissions) {
  const authValue = {
    meta: currentMeta,
    auth: { ...AUTH, user: { ...AUTH.user, permissions } },
    loading: false,
    error: null,
    refresh: vi.fn().mockResolvedValue(true),
    clear: vi.fn(),
  };
  const router = createMemoryRouter(
    [
      { path: '/login', element: <p>login page</p> },
      {
        path: '/',
        element: (
          <>
            <CurrentPath />
            <AppShell />
          </>
        ),
        children: [{ path: '*', element: <p>page body</p> }],
      },
    ],
    { initialEntries: [path] },
  );
  return render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <AuthContext.Provider value={authValue}>
        <RouterProvider router={router} />
      </AuthContext.Provider>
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

  it('discloses profile actions and completes server-first logout', async () => {
    const user = userEvent.setup();
    const { container } = renderShell();
    await user.click(screen.getByRole('button', { name: /test operator/i }));
    expect(screen.getByText('operator@example.org')).toBeVisible();
    await user.click(screen.getByRole('link', { name: 'Profile and access' }));
    expect(screen.getByLabelText('Current path')).toHaveTextContent('/account');
    await user.click(screen.getByRole('button', { name: /test operator/i }));
    await user.click(screen.getByRole('button', { name: 'Sign out' }));
    expect(logout).toHaveBeenCalledOnce();
    expect(await screen.findByText('login page')).toBeVisible();
    expect(container.querySelector('[aria-label="Current path"]')).toBeNull();
  });

  it('hides navigation links outside the effective permissions', () => {
    renderShell('/overview', ['dashboard.read_network']);
    const nav = screen.getByRole('navigation', { name: 'Primary' });
    expect(within(nav).getByRole('link', { name: 'Overview' })).toBeVisible();
    expect(within(nav).queryByRole('link', { name: 'Audit Trail' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Reset demo data' })).not.toBeInTheDocument();
  });

  it('labels the configured live data mode accurately', async () => {
    currentMeta = { ...META, app_data_mode: 'live', data_notice: 'Configured live data.' };
    renderShell();

    expect(await screen.findByText('LIVE MODE · AUTHENTICATED DATA')).toBeVisible();
    expect(
      screen.getByText('Authenticated live-data mode — prototype decision support only'),
    ).toBeVisible();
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
      ['Governance', ['Audit Trail', 'User Administration']],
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
        '/users',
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
