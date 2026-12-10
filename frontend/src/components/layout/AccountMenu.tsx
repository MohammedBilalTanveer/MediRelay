import { ChevronDown, LogOut, UserRound } from 'lucide-react';
import { useCallback, useState } from 'react';
import { NavLink, useNavigate } from 'react-router';

import { useAuth } from '../../app/useAuth';
import { logout } from '../../lib/api/auth';
import { useEscapeKey } from './useEscapeKey';

const MENU_LINK =
  'block rounded-md px-3 py-2 text-sm text-ink hover:bg-surface-subtle focus-visible:outline-primary';

/** Header disclosure with profile links and server-first sign-out (D-070). */
export function AccountMenu() {
  const { auth, clear } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const close = useCallback(() => setOpen(false), []);
  useEscapeKey(open, close);

  const signOut = async () => {
    if (pending) return;
    setPending(true);
    setError(null);
    try {
      await logout();
      clear();
      navigate('/login', { replace: true });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Sign out failed.');
    } finally {
      setPending(false);
    }
  };

  return (
    <div className="relative">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={open ? 'account-disclosure' : undefined}
        onClick={() => {
          setError(null);
          setOpen((value) => !value);
        }}
        className="inline-flex min-h-9 max-w-48 items-center gap-2 rounded-md border border-line bg-surface-raised px-2.5 text-ink hover:bg-surface-subtle focus-visible:outline-primary"
      >
        <UserRound aria-hidden="true" className="size-4 shrink-0 text-secondary-ink" />
        <span className="truncate text-sm font-medium">{auth?.user.display_name ?? 'Account'}</span>
        <ChevronDown aria-hidden="true" className="size-4 shrink-0 text-muted" />
      </button>
      {open ? (
        <div
          id="account-disclosure"
          className="absolute right-0 z-50 mt-2 w-64 rounded-lg border border-line bg-surface p-2 shadow-lg"
        >
          <div className="border-b border-line px-3 py-2">
            <p className="truncate text-sm font-semibold text-ink">{auth?.user.display_name}</p>
            <p className="truncate text-xs text-ink-muted">{auth?.user.email}</p>
          </div>
          <nav aria-label="Account">
            <NavLink to="/account" onClick={() => setOpen(false)} className={`mt-1 ${MENU_LINK}`}>
              Profile and access
            </NavLink>
            <NavLink to="/change-password" onClick={() => setOpen(false)} className={MENU_LINK}>
              Change password
            </NavLink>
          </nav>
          {error ? (
            <p role="alert" className="px-3 py-2 text-xs text-critical-ink">
              {error}
            </p>
          ) : null}
          <button
            type="button"
            disabled={pending}
            onClick={() => void signOut()}
            className="mt-1 flex w-full items-center gap-2 rounded-md border-t border-line px-3 py-2 text-left text-sm font-medium text-critical-ink hover:bg-critical/5 disabled:opacity-60 focus-visible:outline-primary"
          >
            <LogOut aria-hidden="true" className="size-4" />
            {pending ? 'Signing out…' : 'Sign out'}
          </button>
        </div>
      ) : null}
    </div>
  );
}
