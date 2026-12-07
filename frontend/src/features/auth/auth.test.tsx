import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { createMemoryRouter, RouterProvider } from 'react-router';

import { apiRequest } from '../../lib/api/client';
import { AuthProvider } from '../../lib/auth/AuthProvider';
import {
  clearSession,
  getAccessToken,
  resetSessionForTests,
  setSession,
} from '../../lib/auth/session';
import { jsonResponse } from '../../test/render';
import type { CurrentUser, LoginResponse } from '../../types/api';
import { LoginPage } from './LoginPage';
import { RequireAuth } from './RequireAuth';

const USER: CurrentUser = {
  id: 'u1',
  email: 'coordinator@medirelay.test',
  display_name: 'Regional Coordinator (demo)',
  role: 'regional_coordinator',
  facility: null,
  permissions: ['network:read'],
};

const FUTURE = new Date(Date.now() + 60 * 60_000).toISOString();

function renderApp(initial: string) {
  const router = createMemoryRouter(
    [
      { path: '/login', element: <LoginPage /> },
      {
        path: '/secret',
        element: (
          <RequireAuth>
            <p>Secret page</p>
          </RequireAuth>
        ),
      },
    ],
    { initialEntries: [initial] },
  );
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <AuthProvider>
        <RouterProvider router={router} />
      </AuthProvider>
    </QueryClientProvider>,
  );
  return router;
}

beforeEach(() => {
  window.sessionStorage.clear();
  resetSessionForTests();
});

afterEach(() => {
  window.sessionStorage.clear();
});

describe('session store', () => {
  it('ignores expired sessions and survives a reload via sessionStorage', () => {
    setSession('tok', FUTURE);
    resetSessionForTests();
    expect(getAccessToken()).toBe('tok');
    setSession('old', new Date(Date.now() - 1000).toISOString());
    expect(getAccessToken()).toBeNull();
    expect(window.sessionStorage.getItem('medirelay.session')).toBeNull();
  });
});

describe('apiRequest auth', () => {
  it('sends the bearer token and clears the session on 401', async () => {
    setSession('tok', FUTURE);
    const fetchMock = vi.fn(() =>
      Promise.resolve(
        jsonResponse({ error: { code: 'UNAUTHENTICATED', message: 'x', details: {} } }, 401),
      ),
    );
    vi.stubGlobal('fetch', fetchMock);
    await expect(apiRequest('/api/v1/auth/me')).rejects.toMatchObject({ status: 401 });
    const init = (fetchMock.mock.calls[0] as unknown as [string, RequestInit])[1];
    expect(new Headers(init.headers).get('Authorization')).toBe('Bearer tok');
    expect(getAccessToken()).toBeNull();
  });
});

describe('login flow', () => {
  it('redirects anonymous users to login, then back after signing in', async () => {
    const response: LoginResponse = {
      access_token: 'tok',
      token_type: 'bearer',
      expires_at: FUTURE,
      user: USER,
    };
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(jsonResponse(response))),
    );
    const router = renderApp('/secret');
    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument();

    const user = userEvent.setup();
    await user.type(screen.getByLabelText('Email'), USER.email);
    await user.type(screen.getByLabelText('Password'), 'pw');
    await user.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByText('Secret page')).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/secret');
    expect(getAccessToken()).toBe('tok');
    clearSession();
    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument();
  });

  it('shows the API error without revealing which field was wrong', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        Promise.resolve(
          jsonResponse(
            { error: { code: 'INVALID_CREDENTIALS', message: 'server text', details: {} } },
            401,
          ),
        ),
      ),
    );
    renderApp('/login');
    const user = userEvent.setup();
    await user.type(screen.getByLabelText('Email'), 'x@y.test');
    await user.type(screen.getByLabelText('Password'), 'bad');
    await user.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Email or password is incorrect.');
    expect(screen.getByLabelText('Password')).toHaveValue('');
  });

  it('restores a stored session via /auth/me', async () => {
    setSession('tok', FUTURE);
    resetSessionForTests();
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(jsonResponse(USER))),
    );
    renderApp('/secret');
    expect(await screen.findByText('Secret page')).toBeInTheDocument();
  });
});
