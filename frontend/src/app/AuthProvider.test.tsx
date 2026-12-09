import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { AuthMeResponse, MetaResponse } from '../types/api';
import { fetchAuthMe } from '../lib/api/auth';
import { fetchMeta } from '../lib/api/system';
import { AuthProvider } from './AuthProvider';
import { useAuth } from './useAuth';

vi.mock('../lib/api/auth', () => ({
  fetchAuthMe: vi.fn(),
}));
vi.mock('../lib/api/system', () => ({
  fetchMeta: vi.fn(),
}));

const meta: MetaResponse = {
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
const auth: AuthMeResponse = {
  user: {
    id: 'user-id',
    email: 'operator@example.org',
    display_name: 'Synthetic Operator',
    status: 'active',
    must_change_password: false,
    organization_ids: [],
    facility_ids: [],
    roles: ['viewer'],
    permissions: ['dashboard.read_network'],
  },
  csrf_token: 'csrf-token',
};

function CurrentUser() {
  const { auth: current, loading } = useAuth();
  return <output>{loading ? 'loading' : (current?.user.display_name ?? 'signed out')}</output>;
}

describe('AuthProvider', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(fetchMeta).mockResolvedValue(meta);
    vi.mocked(fetchAuthMe).mockResolvedValue(auth);
  });

  it('validates a session in synthetic mode rather than opening anonymously', async () => {
    render(
      <QueryClientProvider client={new QueryClient()}>
        <AuthProvider>
          <CurrentUser />
        </AuthProvider>
      </QueryClientProvider>,
    );

    expect(await screen.findByText('Synthetic Operator')).toBeInTheDocument();
    expect(fetchAuthMe).toHaveBeenCalledOnce();
  });
});
