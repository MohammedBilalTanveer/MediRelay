import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { useAuth } from '../../app/useAuth';
import { changePassword, login, signup } from '../../lib/api/auth';
import type { AuthMeResponse } from '../../types/api';
import { ChangePasswordPage, LoginPage, PendingApprovalPage, SignupPage } from './AuthPages';

vi.mock('../../lib/api/auth', () => ({
  login: vi.fn(),
  signup: vi.fn(),
  changePassword: vi.fn(),
}));

vi.mock('../../app/useAuth', () => ({
  useAuth: vi.fn(),
}));

function CurrentPath() {
  const location = useLocation();
  return <output aria-label="Current path">{location.pathname}</output>;
}

function renderAt(path: '/login' | '/signup' | '/account-pending-approval' | '/change-password') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <CurrentPath />
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/signup" element={<SignupPage />} />
        <Route path="/account-pending-approval" element={<PendingApprovalPage />} />
        <Route path="/change-password" element={<ChangePasswordPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('authentication pages', () => {
  const refresh = vi.fn();
  const authResponse: AuthMeResponse = {
    user: {
      id: 'test-user',
      email: 'staff@example.org',
      display_name: 'Test Operator',
      status: 'active',
      must_change_password: false,
      organization_ids: [],
      facility_ids: [],
      roles: [],
      permissions: [],
    },
    csrf_token: 'csrf-test-token',
  };

  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(useAuth).mockReturnValue({
      meta: null,
      auth: null,
      loading: false,
      error: null,
      refresh,
      clear: vi.fn(),
    });
    refresh.mockResolvedValue(true);
    vi.mocked(login).mockResolvedValue(authResponse);
    vi.mocked(signup).mockResolvedValue({ status: 'request_received' });
    vi.mocked(changePassword).mockResolvedValue({ ok: true });
  });

  it('renders labelled login fields with password-manager autocomplete', () => {
    renderAt('/login');

    expect(screen.getByRole('heading', { name: 'Welcome back' })).toBeVisible();
    expect(screen.getByLabelText('Work email')).toHaveAttribute('autocomplete', 'username');
    expect(screen.getByLabelText('Password')).toHaveAttribute('autocomplete', 'current-password');
    expect(screen.getByText(/contact your organization administrator/i)).toBeVisible();
    expect(screen.queryByDisplayValue(/@/)).not.toBeInTheDocument();
    expect(screen.queryByDisplayValue(/password/i)).not.toBeInTheDocument();
  });

  it('supports keyboard-operated password visibility without submitting', async () => {
    const user = userEvent.setup();
    renderAt('/login');

    const password = screen.getByLabelText('Password');
    await user.click(password);
    await user.tab();
    const toggle = screen.getByRole('button', { name: 'Show password' });
    expect(toggle).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'text');
    expect(screen.getByRole('button', { name: 'Hide password' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    expect(login).not.toHaveBeenCalled();
  });

  it('submits existing login handler, retains the email on error, and announces the error', async () => {
    vi.mocked(login).mockRejectedValue(new Error('Email or password is incorrect.'));
    const user = userEvent.setup();
    renderAt('/login');

    await user.type(screen.getByLabelText('Work email'), 'staff@example.org');
    await user.type(screen.getByLabelText('Password'), 'incorrect');
    await user.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Email or password is incorrect.');
    expect(screen.getByLabelText('Work email')).toHaveValue('staff@example.org');
    expect(login).toHaveBeenCalledWith({ email: 'staff@example.org', password: 'incorrect' });
    expect(screen.getByLabelText('Password')).toHaveValue('incorrect');
  });

  it('disables duplicate submission and exposes a loading label', async () => {
    let resolveLogin: (() => void) | undefined;
    vi.mocked(login).mockReturnValue(
      new Promise((resolve) => {
        resolveLogin = () => resolve(authResponse);
      }),
    );
    const user = userEvent.setup();
    renderAt('/login');

    await user.type(screen.getByLabelText('Work email'), 'staff@example.org');
    await user.type(screen.getByLabelText('Password'), 'correct');
    await user.click(screen.getByRole('button', { name: 'Sign in' }));

    const submit = screen.getByRole('button', { name: 'Signing in…' });
    expect(submit).toBeDisabled();
    await user.click(submit);
    expect(login).toHaveBeenCalledTimes(1);
    resolveLogin?.();
    await waitFor(() =>
      expect(screen.getByLabelText('Current path')).toHaveTextContent('/overview'),
    );
  });

  it('shows signup labels, approval notice, and backend password length requirement', () => {
    renderAt('/signup');

    expect(screen.getByRole('heading', { name: 'Request an account' })).toBeVisible();
    expect(screen.getByLabelText('Full name')).toHaveAttribute('autocomplete', 'name');
    expect(screen.getByLabelText('Work email')).toHaveAttribute('autocomplete', 'email');
    expect(screen.getByLabelText('Create password')).toHaveAttribute('minlength', '15');
    expect(screen.getByLabelText('Confirm password')).toHaveAttribute('minlength', '15');
    expect(screen.getByText(/at least 15 characters/i)).toBeVisible();
    expect(screen.getByText(/only after an administrator approves/i)).toBeVisible();
  });

  it('validates password confirmation and supports visibility on both signup fields', async () => {
    const user = userEvent.setup();
    renderAt('/signup');
    const password = screen.getByLabelText('Create password');
    const confirmation = screen.getByLabelText('Confirm password');
    await user.type(password, 'a sufficiently long password');
    await user.type(confirmation, 'a different sufficiently long password');
    fireEvent.blur(confirmation);
    await user.click(screen.getByRole('button', { name: 'Request account' }));

    expect(await screen.findByText('These passwords do not match.')).toBeVisible();
    expect(signup).not.toHaveBeenCalled();
    await user.click(screen.getByRole('button', { name: 'Show create password' }));
    expect(screen.getByLabelText('Create password')).toHaveAttribute('type', 'text');
    await user.click(screen.getByRole('button', { name: 'Show confirm password' }));
    expect(screen.getByLabelText('Confirm password')).toHaveAttribute('type', 'text');
  });

  it('submits signup and navigates to a truthful approval confirmation', async () => {
    const user = userEvent.setup();
    renderAt('/signup');
    await user.type(screen.getByLabelText('Full name'), 'Alex Operator');
    await user.type(screen.getByLabelText('Work email'), 'alex@example.org');
    await user.type(screen.getByLabelText('Create password'), 'a sufficiently long password');
    await user.type(screen.getByLabelText('Confirm password'), 'a sufficiently long password');
    await user.click(screen.getByRole('button', { name: 'Request account' }));

    expect(await screen.findByRole('heading', { name: 'Request received' })).toBeVisible();
    expect(screen.getByText(/if this email address can be registered/i)).toBeVisible();
    expect(screen.getByText(/no email or text notification has been sent/i)).toBeVisible();
    expect(screen.getByRole('link', { name: 'Return to sign in' })).toHaveAttribute(
      'href',
      '/login',
    );
    expect(screen.getByLabelText('Current path')).toHaveTextContent('/account-pending-approval');
    expect(signup).toHaveBeenCalledWith({
      display_name: 'Alex Operator',
      email: 'alex@example.org',
      password: 'a sufficiently long password',
      password_confirmation: 'a sufficiently long password',
    });
  });

  it('shows signup API errors and preserves entered values', async () => {
    vi.mocked(signup).mockRejectedValue(new Error('Unable to submit the account request.'));
    const user = userEvent.setup();
    renderAt('/signup');
    await user.type(screen.getByLabelText('Full name'), 'Alex Operator');
    await user.type(screen.getByLabelText('Work email'), 'alex@example.org');
    await user.type(screen.getByLabelText('Create password'), 'a sufficiently long password');
    await user.type(screen.getByLabelText('Confirm password'), 'a sufficiently long password');
    await user.click(screen.getByRole('button', { name: 'Request account' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Unable to submit the account request.',
    );
    expect(screen.getByLabelText('Work email')).toHaveValue('alex@example.org');
  });

  it('renders the standalone pending approval route with sign-in navigation', () => {
    renderAt('/account-pending-approval');

    expect(screen.getByRole('heading', { name: 'Request received' })).toBeVisible();
    expect(screen.getByRole('link', { name: 'Return to sign in' })).toHaveAttribute(
      'href',
      '/login',
    );
    expect(screen.getByText(/operational features/i)).toBeVisible();
  });

  it('renders change password as an in-app page, not a second main landmark', () => {
    renderAt('/change-password');
    // The route is mounted inside the app shell, which already provides <main>.
    expect(screen.queryByRole('main')).not.toBeInTheDocument();
    expect(screen.queryByRole('complementary', { name: 'About MediRelay Sentinel' })).toBeNull();
    expect(screen.getByRole('heading', { level: 1, name: 'Change password' })).toBeVisible();
  });

  it('changes the password and refreshes the session before continuing', async () => {
    const user = userEvent.setup();
    renderAt('/change-password');
    await user.type(screen.getByLabelText('Current password'), 'temporary password');
    await user.type(screen.getByLabelText('New password'), 'a newly selected long password');
    await user.click(screen.getByRole('button', { name: 'Change password' }));

    expect(await screen.findByText('Password changed.')).toBeVisible();
    expect(changePassword).toHaveBeenCalledWith({
      current_password: 'temporary password',
      new_password: 'a newly selected long password',
    });
    expect(refresh).toHaveBeenCalledWith(true);
    expect(screen.getByRole('link', { name: 'Continue to MediRelay' })).toHaveAttribute(
      'href',
      '/overview',
    );
  });
});
