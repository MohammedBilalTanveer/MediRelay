import { useQuery } from '@tanstack/react-query';

import { apiRequest } from '../../lib/api/client';
import type { NetworkOverview } from './types';

/** Shares the `network` key prefix that workflow mutations invalidate. */
export const networkKeys = {
  overview: () => ['network', 'overview'] as const,
};

export function fetchNetworkOverview(): Promise<NetworkOverview> {
  return apiRequest('/api/v1/network/overview');
}

export function useNetworkOverview() {
  return useQuery({ queryKey: networkKeys.overview(), queryFn: fetchNetworkOverview });
}
