import { useQueryClient } from '@tanstack/react-query';
import { type ReactNode, useCallback, useEffect, useMemo, useState } from 'react';

import type { CurrentUser } from '../../types/api';
import { fetchCurrentUser, login as loginRequest } from '../api/auth';
import { AuthContext, type AuthContextValue, type AuthStatus } from './authContext';
import { clearSession, getAccessToken, onSessionCleared, setSession } from './session';

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [status, setStatus] = useState<AuthStatus>(() =>
    getAccessToken() ? 'loading' : 'anonymous',
  );

  // Restore a session from this tab's storage.
  useEffect(() => {
    if (status !== 'loading') return;
    let cancelled = false;
    fetchCurrentUser()
      .then((me) => {
        if (cancelled) return;
        setUser(me);
        setStatus('authenticated');
      })
      .catch(() => {
        if (cancelled) return;
        clearSession();
        setUser(null);
        setStatus('anonymous');
      });
    return () => {
      cancelled = true;
    };
  }, [status]);

  // Any 401 on an authenticated request ends the session everywhere.
  useEffect(
    () =>
      onSessionCleared(() => {
        setUser(null);
        setStatus('anonymous');
        queryClient.clear();
      }),
    [queryClient],
  );

  const login = useCallback(
    async (email: string, password: string) => {
      const response = await loginRequest({ email, password });
      queryClient.clear();
      setSession(response.access_token, response.expires_at);
      setUser(response.user);
      setStatus('authenticated');
    },
    [queryClient],
  );

  const logout = useCallback(() => {
    clearSession();
    setUser(null);
    setStatus('anonymous');
    queryClient.clear();
  }, [queryClient]);

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      user,
      login,
      logout,
      can: (permission) => user?.permissions.includes(permission) ?? false,
    }),
    [status, user, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
