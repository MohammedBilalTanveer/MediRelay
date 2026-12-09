import { createContext } from 'react';

import type { AuthMeResponse, MetaResponse } from '../types/api';

export interface AuthContextValue {
  meta: MetaResponse | null;
  auth: AuthMeResponse | null;
  loading: boolean;
  error: unknown | null;
  refresh: (silent?: boolean) => Promise<boolean>;
  clear: () => void;
}

export const AuthContext = createContext<AuthContextValue | null>(null);
