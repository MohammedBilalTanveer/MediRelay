import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query';

import type {
  AnalyticsPage,
  AnomalyRow,
  BacktestResponse,
  EquityResponse,
  StrategyComparison,
} from '../../types/api';
import { apiRequest } from './client';
import { buildQuery } from './inventory';

export interface AnomalyParams {
  facility_id?: string;
  medicine_id?: string;
  page?: number;
  page_size?: number;
}

export interface BacktestParams {
  facility_id?: string;
  medicine_id?: string;
  page?: number;
  page_size?: number;
}

export interface EquityParams {
  lookback_days?: number;
}

export interface StrategyRequest {
  recipient_facility_id: string;
  medicine_id: string;
  horizon_days?: number;
}

export const insightKeys = {
  anomalies: (params: AnomalyParams) => ['anomalies', params] as const,
  backtest: (params: BacktestParams) => ['forecasts', 'backtest', params] as const,
  equity: (params: EquityParams) => ['network', 'equity', params] as const,
};

export function fetchAnomalies(params: AnomalyParams): Promise<AnalyticsPage<AnomalyRow>> {
  return apiRequest(`/api/v1/anomalies${buildQuery({ ...params })}`);
}

export function fetchBacktest(params: BacktestParams): Promise<BacktestResponse> {
  return apiRequest(`/api/v1/forecasts/backtest${buildQuery({ ...params })}`);
}

export function fetchEquity(params: EquityParams): Promise<EquityResponse> {
  return apiRequest(`/api/v1/network/equity${buildQuery({ ...params })}`);
}

/** Read-only strategy comparison (POST only because of the request body; no writes). */
export function compareStrategies(body: StrategyRequest): Promise<StrategyComparison> {
  return apiRequest('/api/v1/redistribution/optimise', { method: 'POST', json: body });
}

export function useAnomalies(params: AnomalyParams) {
  return useQuery({
    queryKey: insightKeys.anomalies(params),
    queryFn: () => fetchAnomalies(params),
    placeholderData: keepPreviousData,
  });
}

export function useBacktest(params: BacktestParams) {
  return useQuery({
    queryKey: insightKeys.backtest(params),
    queryFn: () => fetchBacktest(params),
    placeholderData: keepPreviousData,
  });
}

export function useEquity(params: EquityParams) {
  return useQuery({
    queryKey: insightKeys.equity(params),
    queryFn: () => fetchEquity(params),
    placeholderData: keepPreviousData,
  });
}

export function useCompareStrategies() {
  return useMutation({ mutationFn: compareStrategies });
}
