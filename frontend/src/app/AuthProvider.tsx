import { useEffect, useState, type ReactNode } from 'react';
import { useQueryClient } from '@tanstack/react-query';

import type { AuthMeResponse, MetaResponse } from '../types/api';
import { fetchAuthMe } from '../lib/api/auth';
import { ApiError, setCsrfToken } from '../lib/api/client';
import { fetchMeta } from '../lib/api/system';
import { AuthContext } from './AuthContext';

async function loadAuthState(): Promise<{
  meta: MetaResponse;
  auth: AuthMeResponse | null;
}> {
  const meta = await fetchMeta();
  try {
    return { meta, auth: await fetchAuthMe() };
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      setCsrfToken(null);
      return { meta, auth: null };
    }
    throw error;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [meta, setMeta] = useState<MetaResponse | null>(null);
  const [auth, setAuth] = useState<AuthMeResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown | null>(null);

  const refresh = async (silent = false) => {
    if (!silent) setLoading(true);
    setError(null);
    try {
      const current = await loadAuthState();
      setMeta(current.meta);
      setAuth(current.auth);
      return true;
    } catch (reason) {
      setAuth(null);
      setCsrfToken(null);
      setError(reason);
      return false;
    } finally {
      if (!silent) setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    loadAuthState()
      .then((current) => {
        if (active) {
          setMeta(current.meta);
          setAuth(current.auth);
        }
      })
      .catch((reason: unknown) => {
        if (active) {
          setAuth(null);
          setCsrfToken(null);
          setError(reason);
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const handleUnauthorized = () => {
      queryClient.clear();
      setAuth(null);
      setCsrfToken(null);
      setError(null);
    };
    window.addEventListener('medirelay:unauthorized', handleUnauthorized);
    return () => window.removeEventListener('medirelay:unauthorized', handleUnauthorized);
  }, [queryClient]);

  const clear = () => {
    queryClient.clear();
    setAuth(null);
    setCsrfToken(null);
    setError(null);
  };

  return (
    <AuthContext.Provider value={{ meta, auth, loading, error, refresh, clear }}>
      {children}
    </AuthContext.Provider>
  );
}
