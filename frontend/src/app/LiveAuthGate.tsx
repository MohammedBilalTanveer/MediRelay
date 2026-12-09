import type { ReactNode } from 'react';
import { Navigate } from 'react-router';

import { ErrorState, LoadingState } from '../components/common/QueryState';
import { useAuth } from './useAuth';

export function LiveAuthGate({ children }: { children: ReactNode }) {
  const { meta, auth, loading, error, refresh } = useAuth();
  if (loading) return <LoadingState label="Checking account…" />;
  if (error) {
    return (
      <main className="mx-auto max-w-xl p-6">
        <ErrorState error={error} onRetry={() => void refresh()} />
      </main>
    );
  }
  if (meta?.app_data_mode === 'live' && !auth) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}
