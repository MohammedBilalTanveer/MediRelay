import { useQuery } from '@tanstack/react-query';

import type { HealthResponse, MetaResponse } from '../../types/api';
import { apiRequest } from './client';

export const systemKeys = {
  health: ['system', 'health'] as const,
  meta: ['system', 'meta'] as const,
};

/** GET /health — 503 carries a valid `degraded` body, so it is not treated as an error. */
export function fetchHealth(): Promise<HealthResponse> {
  return apiRequest<HealthResponse>('/health', { acceptStatuses: [503] });
}

export function fetchMeta(): Promise<MetaResponse> {
  return apiRequest<MetaResponse>('/api/v1/meta');
}

export function useHealth() {
  return useQuery({ queryKey: systemKeys.health, queryFn: fetchHealth, refetchInterval: 30_000 });
}

export function useMeta() {
  return useQuery({ queryKey: systemKeys.meta, queryFn: fetchMeta, staleTime: 5 * 60_000 });
}
