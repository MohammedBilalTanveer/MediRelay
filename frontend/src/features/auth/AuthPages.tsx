import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router';

import { PageHeader } from '../../components/common/PageHeader';
import { fieldClass, linkClass } from '../../components/common/DataTable';
import { login, signup, changePassword } from '../../lib/api/auth';
import { useAuth } from '../../app/useAuth';

export function LoginPage() {
  const navigate = useNavigate();
  const auth = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setPending(true);
    setError(null);
    try {
      await login({ email, password });
      if (!(await auth.refresh())) {
        throw new Error('Sign-in succeeded, but the session could not be verified. Try again.');
      }
      navigate('/overview');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Sign-in failed.');
    } finally {
      setPending(false);
    }
  };

  return (
    <main className="mx-auto max-w-md p-6">
      <PageHeader title="Sign in" description="Use your approved MediRelay account." />
      <form
        onSubmit={submit}
        className="mt-4 space-y-4 rounded-md border border-line bg-surface p-5"
      >
        {error ? (
          <p role="alert" className="text-sm text-critical-ink">
            {error}
          </p>
        ) : null}
        <label className="flex flex-col gap-1 text-sm font-medium">
          Email
          <input
            type="email"
            autoComplete="username"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className={fieldClass}
            required
          />
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">
          Password
          <input
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            className={fieldClass}
            required
          />
        </label>
        <button
          type="submit"
          disabled={pending}
          className="w-full rounded-md bg-primary px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          {pending ? 'Signing in…' : 'Sign in'}
        </button>
        <p className="text-sm text-ink-muted">
          No account?{' '}
          <Link to="/signup" className={linkClass}>
            Request one
          </Link>
          .
        </p>
      </form>
    </main>
  );
}

export function SignupPage() {
  const navigate = useNavigate();
  const [displayName, setDisplayName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setPending(true);
    setError(null);
    try {
      await signup({
        display_name: displayName,
        email,
        password,
        password_confirmation: confirmation,
      });
      navigate('/account-pending-approval');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Signup failed.');
    } finally {
      setPending(false);
    }
  };

  return (
    <main className="mx-auto max-w-md p-6">
      <PageHeader title="Request an account" description="Administrator approval is required." />
      <form
        onSubmit={submit}
        className="mt-4 space-y-4 rounded-md border border-line bg-surface p-5"
      >
        {error ? (
          <p role="alert" className="text-sm text-critical-ink">
            {error}
          </p>
        ) : null}
        <label className="flex flex-col gap-1 text-sm font-medium">
          Display name
          <input
            value={displayName}
            onChange={(event) => setDisplayName(event.target.value)}
            className={fieldClass}
            required
          />
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">
          Email
          <input
            type="email"
            autoComplete="username"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className={fieldClass}
            required
          />
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">
          Password
          <input
            type="password"
            autoComplete="new-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            className={fieldClass}
            required
          />
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">
          Confirm password
          <input
            type="password"
            autoComplete="new-password"
            value={confirmation}
            onChange={(event) => setConfirmation(event.target.value)}
            className={fieldClass}
            required
          />
        </label>
        <button
          type="submit"
          disabled={pending}
          className="w-full rounded-md bg-primary px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          {pending ? 'Submitting…' : 'Request account'}
        </button>
        <p className="text-sm text-ink-muted">
          Already approved?{' '}
          <Link to="/login" className={linkClass}>
            Sign in
          </Link>
          .
        </p>
      </form>
    </main>
  );
}

export function PendingApprovalPage() {
  return (
    <main className="mx-auto max-w-md p-6">
      <PageHeader
        title="Account pending approval"
        description="An administrator must assign your role and facility scope."
      />
      <p className="mt-4 text-sm text-ink-muted">No operational permissions have been granted.</p>
      <Link to="/login" className={linkClass}>
        Return to sign in
      </Link>
    </main>
  );
}

export function ChangePasswordPage() {
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    try {
      await changePassword({ current_password: currentPassword, new_password: newPassword });
      setSuccess(true);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Password change failed.');
    }
  };
  return (
    <main className="mx-auto max-w-md p-6">
      <PageHeader title="Change password" />
      {success ? (
        <p role="status" className="mt-4 text-sm text-success-ink">
          Password changed.
        </p>
      ) : (
        <form
          onSubmit={submit}
          className="mt-4 space-y-4 rounded-md border border-line bg-surface p-5"
        >
          {error ? (
            <p role="alert" className="text-sm text-critical-ink">
              {error}
            </p>
          ) : null}
          <label className="flex flex-col gap-1 text-sm font-medium">
            Current password
            <input
              type="password"
              autoComplete="current-password"
              value={currentPassword}
              onChange={(event) => setCurrentPassword(event.target.value)}
              className={fieldClass}
            />
          </label>
          <label className="flex flex-col gap-1 text-sm font-medium">
            New password
            <input
              type="password"
              autoComplete="new-password"
              value={newPassword}
              onChange={(event) => setNewPassword(event.target.value)}
              className={fieldClass}
            />
          </label>
          <button
            type="submit"
            className="w-full rounded-md bg-primary px-4 py-2 text-sm font-medium text-white"
          >
            Change password
          </button>
        </form>
      )}
    </main>
  );
}
