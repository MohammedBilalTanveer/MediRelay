import type { ReactNode } from 'react';
import { Link, Navigate, useLocation } from 'react-router';

import { ErrorState, LoadingState } from '../components/common/QueryState';
import { permissionForPath } from './routePermissions';
import { useAuth } from './useAuth';

export function LiveAuthGate({ children }: { children: ReactNode }) {
  const { meta, auth, loading, error, refresh } = useAuth();
  const location = useLocation();
  if (loading) return <LoadingState label="Checking account…" />;
  if (error) {
    return (
      <main className="mx-auto max-w-xl p-6">
        <ErrorState error={error} onRetry={() => void refresh()} />
      </main>
    );
  }
  if (!meta || !auth) {
    const from = `${location.pathname}${location.search}${location.hash}`;
    return <Navigate to="/login" replace state={{ from }} />;
  }
  if (auth.user.must_change_password && location.pathname !== '/change-password') {
    return <Navigate to="/change-password" replace />;
  }
  const requiredPermission = permissionForPath(location.pathname);
  if (requiredPermission && !auth.user.permissions.includes(requiredPermission)) {
    return (
      <main className="mx-auto max-w-xl space-y-3 rounded-xl border border-line bg-surface p-6">
        <h1 className="text-xl font-semibold text-ink">Access not available</h1>
        <p className="text-sm leading-6 text-ink-muted">
          Your account does not have permission to view this operational area.
        </p>
        <Link className="font-semibold text-primary-ink underline" to="/overview">
          Return to overview
        </Link>
      </main>
    );
  }
  return <>{children}</>;
}
