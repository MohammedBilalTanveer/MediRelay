import { type FormEvent, useState } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router';

import { ApiError } from '../../lib/api/client';
import { useAuth } from '../../lib/auth/authContext';

function loginErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === 'INVALID_CREDENTIALS') return 'Email or password is incorrect.';
    if (error.code === 'RATE_LIMITED') return error.message;
    if (error.code === 'VALIDATION_ERROR') return 'Enter your email and password.';
    if (error.status === 0) return 'Unable to reach the MediRelay API. Is the backend running?';
    return error.message;
  }
  return 'Sign-in failed unexpectedly. Try again.';
}

function safeRedirect(state: unknown): string {
  const from = (state as { from?: unknown } | null)?.from;
  // Only same-app paths; never protocol-relative or absolute URLs.
  return typeof from === 'string' && from.startsWith('/') && !from.startsWith('//') ? from : '/';
}

export function LoginPage() {
  const { status, login } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const target = safeRedirect(location.state);
  if (status === 'authenticated') return <Navigate to={target} replace />;

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      void navigate(target, { replace: true });
    } catch (err) {
      setError(loginErrorMessage(err));
      setPassword('');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main id="main" className="flex min-h-screen items-center justify-center bg-canvas px-4 py-12">
      <div className="w-full max-w-sm">
        <div className="mb-6 text-center">
          <p className="text-xs font-semibold tracking-widest text-primary uppercase">
            MediRelay Sentinel
          </p>
          <h1 className="mt-1 text-2xl font-semibold">Sign in</h1>
          <p className="mt-1 text-sm text-ink-muted">Medicine supply decision support</p>
        </div>
        <form
          onSubmit={(event) => void onSubmit(event)}
          noValidate
          className="space-y-4 rounded-[var(--radius-card)] border border-line bg-surface p-6 shadow-sm"
        >
          {error && (
            <p
              role="alert"
              className="rounded-md border border-critical/40 bg-critical/10 px-3 py-2 text-sm text-critical"
            >
              {error}
            </p>
          )}
          <div>
            <label htmlFor="email" className="block text-sm font-medium">
              Email
            </label>
            <input
              id="email"
              type="email"
              autoComplete="username"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="mt-1 w-full rounded-md border border-line bg-white px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="password" className="block text-sm font-medium">
              Password
            </label>
            <input
              id="password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 w-full rounded-md border border-line bg-white px-3 py-2 text-sm"
            />
          </div>
          <button
            type="submit"
            disabled={submitting || !email || !password}
            className="w-full rounded-md bg-primary px-3 py-2 text-sm font-semibold text-white hover:bg-sidebar-active disabled:cursor-not-allowed disabled:opacity-60"
          >
            {submitting ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
        <p className="mt-4 text-center text-xs text-ink-muted">
          Demo environment. All facilities, medicines and records are synthetic.
        </p>
      </div>
    </main>
  );
}
