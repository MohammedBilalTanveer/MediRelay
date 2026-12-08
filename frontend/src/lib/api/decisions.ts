import { keepPreviousData, useQuery } from '@tanstack/react-query';

import type {
  AnalyticsPage,
  ProcurementRecommendation,
  ProcurementRecommendationStatus,
  RecipientOptions,
  RedistributionOptions,
} from '../../types/api';
import { apiRequest } from './client';
import { buildQuery } from './inventory';

export interface RedistributionParams {
  recipient_facility_id: string;
  medicine_id: string;
  horizon_days?: number | '';
}

export interface RecipientOptionsParams {
  batch_id: string;
  horizon_days?: number | '';
}

export interface ProcurementListParams {
  facility_id?: string;
  medicine_id?: string;
  recommendation_status?: ProcurementRecommendationStatus | '';
  supplier?: string;
  region?: string;
  search?: string;
  page?: number;
  page_size?: number;
}

export const decisionKeys = {
  options: (params: RedistributionParams) => ['redistribution', 'options', params] as const,
  recipients: (params: RecipientOptionsParams) =>
    ['redistribution', 'recipient-options', params] as const,
  procurement: (params: ProcurementListParams) =>
    ['procurement', 'recommendations', params] as const,
};

export function fetchRedistributionOptions(
  params: RedistributionParams,
): Promise<RedistributionOptions> {
  return apiRequest(`/api/v1/redistribution/options${buildQuery({ ...params })}`);
}

export function fetchRecipientOptions(params: RecipientOptionsParams): Promise<RecipientOptions> {
  return apiRequest(`/api/v1/redistribution/recipient-options${buildQuery({ ...params })}`);
}

export function fetchProcurementRecommendations(
  params: ProcurementListParams,
): Promise<AnalyticsPage<ProcurementRecommendation>> {
  return apiRequest(`/api/v1/procurement/recommendations${buildQuery({ ...params })}`);
}

/** Disabled until both a recipient facility and a medicine are chosen. */
export function useRedistributionOptions(params: RedistributionParams) {
  return useQuery({
    queryKey: decisionKeys.options(params),
    queryFn: () => fetchRedistributionOptions(params),
    enabled: Boolean(params.recipient_facility_id && params.medicine_id),
  });
}

export function useRecipientOptions(params: RecipientOptionsParams) {
  return useQuery({
    queryKey: decisionKeys.recipients(params),
    queryFn: () => fetchRecipientOptions(params),
    enabled: Boolean(params.batch_id),
  });
}

export function useProcurementRecommendations(params: ProcurementListParams) {
  return useQuery({
    queryKey: decisionKeys.procurement(params),
    queryFn: () => fetchProcurementRecommendations(params),
    placeholderData: keepPreviousData,
  });
}
