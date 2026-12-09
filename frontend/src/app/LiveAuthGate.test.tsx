import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { describe, expect, it } from 'vitest';

import { AuthContext, type AuthContextValue } from './AuthContext';
import { LiveAuthGate } from './LiveAuthGate';
import { permissionForPath } from './routePermissions';
import type { MetaResponse } from '../types/api';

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

function renderGate(path: string, value: AuthContextValue) {
  function CurrentLocation() {
    const location = useLocation();
    const state = location.state as { from?: string } | null;
    return <output aria-label="Location">{`${location.pathname}|${state?.from ?? ''}`}</output>;
  }

  return render(
    <AuthContext.Provider value={value}>
      <MemoryRouter initialEntries={[path]}>
        <CurrentLocation />
        <Routes>
          <Route path="/login" element={<p>login screen</p>} />
          <Route
            path="*"
            element={
              <LiveAuthGate>
                <p>protected screen</p>
              </LiveAuthGate>
            }
          />
        </Routes>
      </MemoryRouter>
    </AuthContext.Provider>,
  );
}

function context(
  overrides: Partial<NonNullable<AuthContextValue['auth']>['user']> = {},
): AuthContextValue {
  return {
    meta: META,
    auth: {
      user: {
        id: 'user-id',
        email: 'operator@example.org',
        display_name: 'Operator',
        status: 'active',
        must_change_password: false,
        organization_ids: [],
        facility_ids: [],
        roles: ['viewer'],
        permissions: ['dashboard.read_network'],
        ...overrides,
      },
      csrf_token: 'csrf-token',
    },
    loading: false,
    error: null,
    refresh: async () => true,
    clear: () => undefined,
  };
}

describe('LiveAuthGate', () => {
  it('requires a valid session in synthetic mode and preserves the intended URL', () => {
    renderGate('/inventory?page=2', { ...context(), auth: null });
    expect(screen.getByText('login screen')).toBeInTheDocument();
    expect(screen.getByLabelText('Location')).toHaveTextContent('/login|/inventory?page=2');
  });

  it('forces initial accounts to change their password before entering operations', () => {
    renderGate('/overview', context({ must_change_password: true }));
    expect(screen.getByText('protected screen')).toBeInTheDocument();
    expect(screen.getByLabelText('Location')).toHaveTextContent('/change-password|');
  });

  it('allows the password-change route but denies unauthorized operational routes', () => {
    const { unmount } = renderGate('/change-password', context({ must_change_password: true }));
    expect(screen.getByText('protected screen')).toBeInTheDocument();
    unmount();

    renderGate('/activity', context());
    expect(screen.getByRole('heading', { name: 'Access not available' })).toBeInTheDocument();
  });
});

describe('permissionForPath', () => {
  it('maps nested operational paths and leaves account routes session-only', () => {
    expect(permissionForPath('/transfers/transfer-id')).toBe('transfer.proposal.read');
    expect(permissionForPath('/forecasts/accuracy')).toBe('forecast.read');
    expect(permissionForPath('/account')).toBeUndefined();
  });
});
