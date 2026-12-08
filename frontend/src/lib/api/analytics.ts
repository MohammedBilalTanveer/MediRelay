import { keepPreviousData, useQuery } from '@tanstack/react-query';

import type {
  AnalyticsPage,
  ConsumptionTrend,
  DataQualityStatus,
  DashboardSummary,
  ExpiryAssessmentStatus,
  ExpiryRiskLevel,
  ExpiryRiskRow,
  StockoutForecastDetail,
  StockoutRiskLevel,
  StockoutRiskRow,
  TrendWindowDays,
} from '../../types/api';
import { apiRequest } from './client';
import { buildQuery } from './inventory';

export interface DashboardParams {
  facility_id?: string;
  region?: string;
  /** D-058: 7 | 30 | 90 (backend default 30). */
  window_days?: TrendWindowDays;
}

export interface ConsumptionTrendParams {
  medicine_id: string;
  facility_id?: string;
  region?: string;
  window_days?: TrendWindowDays;
}

export interface StockoutListParams {
  facility_id?: string;
  medicine_id?: string;
  risk_level?: StockoutRiskLevel | '';
  data_quality_status?: DataQualityStatus | '';
  horizon_days?: number | '';
  page?: number;
  page_size?: number;
}

export interface ExpiryListParams {
  facility_id?: string;
  medicine_id?: string;
  window_days?: number | '';
  risk_level?: ExpiryRiskLevel | '';
  assessment_status?: ExpiryAssessmentStatus | '';
  data_quality_status?: DataQualityStatus | '';
  page?: number;
  page_size?: number;
}

export const analyticsKeys = {
  dashboard: (params: DashboardParams) => ['dashboard', 'summary', params] as const,
  stockout: (params: StockoutListParams) => ['forecasts', 'stockout', 'list', params] as const,
  stockoutDetail: (facilityId: string, medicineId: string, horizon: number | '') =>
    ['forecasts', 'stockout', 'detail', facilityId, medicineId, horizon] as const,
  expiry: (params: ExpiryListParams) => ['expiry', 'risks', params] as const,
  trend: (params: ConsumptionTrendParams) => ['consumption', 'trend', params] as const,
};

export function fetchConsumptionTrend(params: ConsumptionTrendParams): Promise<ConsumptionTrend> {
  return apiRequest(`/api/v1/consumption/trend${buildQuery({ ...params })}`);
}

/** Disabled until a medicine is chosen: trends never sum units across medicines (C8). */
export function useConsumptionTrend(params: ConsumptionTrendParams) {
  return useQuery({
    queryKey: analyticsKeys.trend(params),
    queryFn: () => fetchConsumptionTrend(params),
    enabled: params.medicine_id !== '',
    placeholderData: keepPreviousData,
  });
}

export function fetchDashboardSummary(params: DashboardParams = {}): Promise<DashboardSummary> {
  return apiRequest(`/api/v1/dashboard/summary${buildQuery({ ...params })}`);
}

export function fetchStockoutRisks(
  params: StockoutListParams,
): Promise<AnalyticsPage<StockoutRiskRow>> {
  return apiRequest(`/api/v1/forecasts/stockout${buildQuery({ ...params })}`);
}

export function fetchStockoutDetail(
  facilityId: string,
  medicineId: string,
  horizonDays?: number | '',
): Promise<StockoutForecastDetail> {
  return apiRequest(
    `/api/v1/forecasts/stockout/${encodeURIComponent(facilityId)}/${encodeURIComponent(
      medicineId,
    )}${buildQuery({ horizon_days: horizonDays })}`,
  );
}

export function fetchExpiryRisks(params: ExpiryListParams): Promise<AnalyticsPage<ExpiryRiskRow>> {
  return apiRequest(`/api/v1/expiry/risks${buildQuery({ ...params })}`);
}

export function useDashboardSummary(params: DashboardParams = {}) {
  return useQuery({
    queryKey: analyticsKeys.dashboard(params),
    queryFn: () => fetchDashboardSummary(params),
  });
}

export function useStockoutRisks(params: StockoutListParams) {
  return useQuery({
    queryKey: analyticsKeys.stockout(params),
    queryFn: () => fetchStockoutRisks(params),
    placeholderData: keepPreviousData,
  });
}

export function useStockoutDetail(
  facilityId: string,
  medicineId: string,
  horizonDays?: number | '',
) {
  return useQuery({
    queryKey: analyticsKeys.stockoutDetail(facilityId, medicineId, horizonDays ?? ''),
    queryFn: () => fetchStockoutDetail(facilityId, medicineId, horizonDays),
  });
}

export function useExpiryRisks(params: ExpiryListParams) {
  return useQuery({
    queryKey: analyticsKeys.expiry(params),
    queryFn: () => fetchExpiryRisks(params),
    placeholderData: keepPreviousData,
  });
}
