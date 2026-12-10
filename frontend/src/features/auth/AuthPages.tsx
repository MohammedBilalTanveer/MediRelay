import { useState, type FormEvent, type ReactNode } from 'react';
import { Link, useLocation, useNavigate } from 'react-router';
import { AtSign, BadgeCheck, CircleHelp, UserRound } from 'lucide-react';

import { useAuth } from '../../app/useAuth';
import { linkClass } from '../../components/common/DataTable';
import { changePassword, login, signup } from '../../lib/api/auth';
import {
  AuthErrorMessage,
  AuthInfoMessage,
  AuthSubmitButton,
  AuthTextField,
  PasswordField,
} from './AuthFields';
import { AuthLayout } from './AuthLayout';

function AuthFormFooter({ children }: { children: ReactNode }) {
  return (
    <div className="border-t border-line pt-5 text-center text-sm text-ink-muted">{children}</div>
  );
}

export function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const auth = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (pending) return;
    setPending(true);
    setError(null);
    try {
      await login({ email, password });
      if (!(await auth.refresh())) {
        throw new Error('Sign-in succeeded, but the session could not be verified. Try again.');
      }
      const requestedPath = (location.state as { from?: unknown } | null)?.from;
      const returnPath =
        typeof requestedPath === 'string' &&
        requestedPath.startsWith('/') &&
        !requestedPath.startsWith('//')
          ? requestedPath
          : '/overview';
      navigate(returnPath, { replace: true });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Sign-in failed.');
    } finally {
      setPending(false);
    }
  };

  return (
    <AuthLayout
      title="Welcome back"
      description="Sign in to continue to your MediRelay operations workspace."
    >
      <form onSubmit={submit} className="space-y-5" aria-label="Sign in">
        {error ? <AuthErrorMessage>{error}</AuthErrorMessage> : null}
        <AuthTextField
          id="login-email"
          label="Work email"
          type="email"
          icon={AtSign}
          autoComplete="username"
          autoCapitalize="none"
          spellCheck={false}
          placeholder="name@organization.org"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          required
          maxLength={254}
        />
        <PasswordField
          id="login-password"
          label="Password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          autoComplete="current-password"
          maxLength={1024}
        />
        <div className="flex items-start gap-2 rounded-lg px-0.5 text-xs leading-5 text-ink-muted">
          <CircleHelp aria-hidden="true" size={15} className="mt-0.5 shrink-0 text-secondary-ink" />
          <p>Need help accessing your account? Contact your organization administrator.</p>
        </div>
        <AuthSubmitButton pending={pending} pendingLabel="Signing in…">
          Sign in
        </AuthSubmitButton>
        <AuthFormFooter>
          Don’t have an account?{' '}
          <Link to="/signup" className={linkClass}>
            Request access
          </Link>
        </AuthFormFooter>
      </form>
    </AuthLayout>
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
  const [passwordTouched, setPasswordTouched] = useState(false);
  const [confirmationTouched, setConfirmationTouched] = useState(false);

  const passwordError =
    passwordTouched && password.length > 0 && password.length < 15
      ? 'Use at least 15 characters.'
      : undefined;
  const confirmationError =
    confirmationTouched && confirmation.length > 0 && confirmation !== password
      ? 'These passwords do not match.'
      : undefined;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (pending) return;
    if (password !== confirmation) {
      setConfirmationTouched(true);
      return;
    }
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
    <AuthLayout
      title="Request an account"
      description="Create your access request. An administrator will review it."
      eyebrow="Get started"
    >
      <form onSubmit={submit} className="space-y-4" aria-label="Request an account">
        <AuthInfoMessage>
          Access to operational data is granted only after an administrator approves your account.
        </AuthInfoMessage>
        {error ? <AuthErrorMessage>{error}</AuthErrorMessage> : null}
        <AuthTextField
          id="signup-name"
          label="Full name"
          type="text"
          icon={UserRound}
          autoComplete="name"
          placeholder="Your name"
          value={displayName}
          onChange={(event) => setDisplayName(event.target.value)}
          required
          minLength={2}
          maxLength={100}
        />
        <AuthTextField
          id="signup-email"
          label="Work email"
          type="email"
          icon={AtSign}
          autoComplete="email"
          autoCapitalize="none"
          spellCheck={false}
          placeholder="name@organization.org"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          required
          maxLength={254}
        />
        <PasswordField
          id="signup-password"
          label="Create password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          onBlur={() => setPasswordTouched(true)}
          autoComplete="new-password"
          hint="Use at least 15 characters."
          error={passwordError}
          minLength={15}
          maxLength={1024}
        />
        <PasswordField
          id="signup-confirm-password"
          label="Confirm password"
          value={confirmation}
          onChange={(event) => setConfirmation(event.target.value)}
          onBlur={() => setConfirmationTouched(true)}
          autoComplete="new-password"
          error={confirmationError}
          minLength={15}
          maxLength={1024}
        />
        <AuthSubmitButton pending={pending} pendingLabel="Submitting request…">
          Request account
        </AuthSubmitButton>
        <AuthFormFooter>
          Already have an approved account?{' '}
          <Link to="/login" className={linkClass}>
            Sign in
          </Link>
        </AuthFormFooter>
      </form>
    </AuthLayout>
  );
}

export function PendingApprovalPage() {
  return (
    <AuthLayout
      title="Request received"
      description="Your account request was submitted successfully."
      eyebrow="Awaiting review"
    >
      <div className="space-y-5">
        <div className="grid size-14 place-items-center rounded-2xl border border-success/20 bg-[#f2f7f3] text-success-ink">
          <BadgeCheck aria-hidden="true" size={28} strokeWidth={1.8} />
        </div>
        <AuthInfoMessage tone="success">
          If this email address can be registered, an administrator will review its access before
          operational features are available. No email or text notification has been sent.
        </AuthInfoMessage>
        <div className="rounded-xl border border-line bg-surface-subtle p-4">
          <p className="text-sm font-semibold text-ink">What happens next?</p>
          <p className="mt-1.5 text-sm leading-6 text-ink-muted">
            Contact an administrator for an update. If you already have an approved account, return
            here to sign in.
          </p>
        </div>
        <Link
          to="/login"
          className="flex min-h-12 w-full items-center justify-center rounded-xl bg-sidebar px-5 py-3 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-[#23465a] focus-visible:outline-primary"
        >
          Return to sign in
        </Link>
      </div>
    </AuthLayout>
  );
}

export function ChangePasswordPage() {
  const auth = useAuth();
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);
  const [pending, setPending] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (pending) return;
    setPending(true);
    setError(null);
    try {
      await changePassword({ current_password: currentPassword, new_password: newPassword });
      if (!(await auth.refresh(true))) {
        throw new Error('Password changed, but the new session could not be verified.');
      }
      setSuccess(true);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Password change failed.');
    } finally {
      setPending(false);
    }
  };

  return (
    // Rendered inside the signed-in app shell, so it uses the in-app page layout: the full-screen
    // sign-in layout here nested a second <main> landmark inside the shell's.
    <div className="mx-auto max-w-xl space-y-6">
      <header>
        <p className="text-xs font-semibold tracking-[0.12em] text-ink uppercase">
          Account security
        </p>
        <h1 className="mt-1 text-2xl font-semibold text-ink">Change password</h1>
        <p className="mt-1 text-sm text-ink-muted">
          Choose a new password to protect your account.
        </p>
      </header>
      <section
        aria-label="Password change"
        className="rounded-[var(--radius-card)] border border-line bg-surface p-6 shadow-sm"
      >
        {success ? (
          <div className="space-y-4">
            <AuthInfoMessage tone="success">Password changed.</AuthInfoMessage>
            <Link
              to="/overview"
              className="flex min-h-12 w-full items-center justify-center rounded-xl bg-sidebar px-5 py-3 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-[#23465a] focus-visible:outline-primary"
            >
              Continue to MediRelay
            </Link>
          </div>
        ) : (
          <form onSubmit={submit} className="space-y-5" aria-label="Change password">
            {error ? <AuthErrorMessage>{error}</AuthErrorMessage> : null}
            <PasswordField
              id="current-password"
              label="Current password"
              value={currentPassword}
              onChange={(event) => setCurrentPassword(event.target.value)}
              autoComplete="current-password"
            />
            <PasswordField
              id="new-password"
              label="New password"
              value={newPassword}
              onChange={(event) => setNewPassword(event.target.value)}
              autoComplete="new-password"
              hint="Use at least 15 characters."
              minLength={15}
              maxLength={1024}
            />
            <AuthSubmitButton pending={pending} pendingLabel="Updating password…">
              Change password
            </AuthSubmitButton>
          </form>
        )}
      </section>
    </div>
  );
}
