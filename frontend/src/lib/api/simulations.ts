import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import type {
  Page,
  ScenarioComparison,
  ScenarioProposalCreate,
  ScenarioRun,
  ScenarioRunCreate,
  ScenarioRunSummary,
  TransferDetail,
} from '../../types/api';
import { apiRequest } from './client';
import { buildQuery } from './inventory';
import { invalidateAffected } from './workflow';

export const simulationKeys = {
  list: (page: number) => ['simulations', 'list', page] as const,
  detail: (id: string) => ['simulations', 'detail', id] as const,
  comparison: (id: string) => ['simulations', 'comparison', id] as const,
};

const enc = encodeURIComponent;

export function fetchSimulations(page: number): Promise<Page<ScenarioRunSummary>> {
  return apiRequest(`/api/v1/simulations${buildQuery({ page })}`);
}

export function fetchSimulation(id: string): Promise<ScenarioRun> {
  return apiRequest(`/api/v1/simulations/${enc(id)}`);
}

export function fetchSimulationComparison(id: string): Promise<ScenarioComparison> {
  return apiRequest(`/api/v1/simulations/${enc(id)}/comparison`);
}

/** Demo action: evaluates the scenario on an isolated snapshot (live inventory is unchanged). */
export function runSimulation(body: ScenarioRunCreate): Promise<ScenarioRun> {
  return apiRequest('/api/v1/simulations/run', { method: 'POST', json: body });
}

/** Demo action: proposes a live transfer, revalidated by the backend against live data. */
export function createScenarioProposal(
  id: string,
  body: ScenarioProposalCreate,
): Promise<TransferDetail> {
  return apiRequest(`/api/v1/simulations/${enc(id)}/proposals`, { method: 'POST', json: body });
}

export function useSimulations(page: number) {
  return useQuery({
    queryKey: simulationKeys.list(page),
    queryFn: () => fetchSimulations(page),
    placeholderData: keepPreviousData,
  });
}

export function useSimulation(id: string) {
  return useQuery({ queryKey: simulationKeys.detail(id), queryFn: () => fetchSimulation(id) });
}

export function useSimulationComparison(id: string) {
  return useQuery({
    queryKey: simulationKeys.comparison(id),
    queryFn: () => fetchSimulationComparison(id),
  });
}

export function useRunSimulation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: runSimulation,
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: ['simulations'] }),
        queryClient.invalidateQueries({ queryKey: ['audit'] }),
      ]).then(() => undefined),
  });
}

export function useCreateScenarioProposal(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: ScenarioProposalCreate) => createScenarioProposal(id, body),
    onSuccess: () => invalidateAffected(queryClient),
  });
}
