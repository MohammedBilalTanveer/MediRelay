import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { AuthContext } from '../../app/AuthContext';
import type { AuthMeResponse, AuthSession } from '../../types/api';
import { fetchAuthSessions, revokeAuthSession } from '../../lib/api/auth';
import { AccountPage } from './AccountPage';

vi.mock('../../lib/api/auth', () => ({
  fetchAuthSessions: vi.fn(),
  revokeAuthSession: vi.fn(),
}));

const auth: AuthMeResponse = {
  user: {
    id: 'user-id',
    email: 'operator@example.org',
    display_name: 'Alex Operator',
    status: 'active',
    must_change_password: false,
    organization_ids: ['org-id'],
    facility_ids: ['facility-id'],
    roles: ['inventory_officer'],
    permissions: ['inventory.read'],
  },
  csrf_token: 'csrf-token',
};

const sessions: AuthSession[] = [
  {
    id: 'current-id',
    is_current: true,
    created_at: '2026-12-01T10:00:00Z',
    last_seen_at: '2026-12-09T10:00:00Z',
    idle_expires_at: '2026-12-09T22:00:00Z',
    absolute_expires_at: '2026-12-15T10:00:00Z',
    user_agent_summary: 'Current browser',
  },
  {
    id: 'other-id',
    is_current: false,
    created_at: '2026-12-01T10:00:00Z',
    last_seen_at: '2026-12-08T10:00:00Z',
    idle_expires_at: '2026-12-08T22:00:00Z',
    absolute_expires_at: '2026-12-15T10:00:00Z',
    user_agent_summary: 'Other browser',
  },
];

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(fetchAuthSessions).mockResolvedValue({ items: sessions });
  vi.mocked(revokeAuthSession).mockResolvedValue({ ok: true });
});

function renderPage() {
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <AuthContext.Provider
        value={{
          meta: null,
          auth,
          loading: false,
          error: null,
          refresh: async () => true,
          clear: () => undefined,
        }}
      >
        <MemoryRouter>
          <AccountPage />
        </MemoryRouter>
      </AuthContext.Provider>
    </QueryClientProvider>,
  );
}

describe('AccountPage', () => {
  it('shows backend-sourced profile, access scope, and active sessions', async () => {
    renderPage();
    expect(screen.getByRole('heading', { name: 'Profile and access' })).toBeVisible();
    expect(screen.getByText('Alex Operator')).toBeVisible();
    expect(screen.getByText('operator@example.org')).toBeVisible();
    expect(screen.getByText('inventory_officer')).toBeVisible();
    expect(screen.getByText('org-id')).toBeVisible();
    expect(screen.getByText('facility-id')).toBeVisible();
    expect(await screen.findByText('Other browser')).toBeVisible();
    expect(screen.getByText('This device')).toBeVisible();
  });

  it('revokes another session and reloads the active-session list', async () => {
    const user = userEvent.setup();
    renderPage();
    await user.click(await screen.findByRole('button', { name: 'Revoke' }));

    expect(vi.mocked(revokeAuthSession).mock.calls[0]?.[0]).toBe('other-id');
    await waitFor(() => expect(fetchAuthSessions).toHaveBeenCalledTimes(2));
  });
});
