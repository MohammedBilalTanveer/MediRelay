import { keepPreviousData, useQuery } from '@tanstack/react-query';

import type {
  BatchDetail,
  BatchRow,
  BatchSort,
  BatchStatus,
  FacilityDetail,
  FacilityInventorySummary,
  FacilityStatus,
  FacilitySummary,
  FacilityType,
  Medicine,
  Page,
  StorageRequirement,
} from '../../types/api';
import { apiRequest } from './client';

type ParamValue = string | number | boolean | null | undefined;

/** Builds a query string with URLSearchParams, omitting empty values. */
export function buildQuery(params: Record<string, ParamValue>): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '') continue;
    query.set(key, String(value));
  }
  const text = query.toString();
  return text ? `?${text}` : '';
}

export interface FacilityListParams {
  search?: string;
  facility_type?: FacilityType | '';
  status?: FacilityStatus | '';
  region?: string;
  page?: number;
  page_size?: number;
}

export interface MedicineListParams {
  search?: string;
  is_active?: boolean;
  storage_requirement?: StorageRequirement | '';
  page?: number;
  page_size?: number;
}

export interface InventoryListParams {
  facility_id?: string;
  medicine_id?: string;
  status?: BatchStatus | '';
  expiring_within_days?: number | '';
  search?: string;
  sort?: BatchSort;
  page?: number;
  page_size?: number;
}

export const inventoryKeys = {
  facilities: (params: FacilityListParams) => ['facilities', 'list', params] as const,
  facility: (id: string) => ['facilities', 'detail', id] as const,
  facilitySummary: (id: string) => ['facilities', 'inventory-summary', id] as const,
  medicines: (params: MedicineListParams) => ['medicines', 'list', params] as const,
  batches: (params: InventoryListParams) => ['inventory', 'list', params] as const,
  batch: (id: string) => ['inventory', 'batch', id] as const,
};

export function fetchFacilities(params: FacilityListParams): Promise<Page<FacilitySummary>> {
  return apiRequest(`/api/v1/facilities${buildQuery({ ...params })}`);
}

export function fetchFacility(id: string): Promise<FacilityDetail> {
  return apiRequest(`/api/v1/facilities/${encodeURIComponent(id)}`);
}

export function fetchFacilityInventorySummary(id: string): Promise<FacilityInventorySummary> {
  return apiRequest(`/api/v1/facilities/${encodeURIComponent(id)}/inventory-summary`);
}

export function fetchMedicines(params: MedicineListParams): Promise<Page<Medicine>> {
  return apiRequest(`/api/v1/medicines${buildQuery({ ...params })}`);
}

export function fetchBatches(params: InventoryListParams): Promise<Page<BatchRow>> {
  return apiRequest(`/api/v1/inventory${buildQuery({ ...params })}`);
}

export function fetchBatch(id: string): Promise<BatchDetail> {
  return apiRequest(`/api/v1/inventory/batches/${encodeURIComponent(id)}`);
}

export function useFacilities(params: FacilityListParams) {
  return useQuery({
    queryKey: inventoryKeys.facilities(params),
    queryFn: () => fetchFacilities(params),
    placeholderData: keepPreviousData,
  });
}

export function useFacility(id: string) {
  return useQuery({ queryKey: inventoryKeys.facility(id), queryFn: () => fetchFacility(id) });
}

export function useFacilityInventorySummary(id: string) {
  return useQuery({
    queryKey: inventoryKeys.facilitySummary(id),
    queryFn: () => fetchFacilityInventorySummary(id),
  });
}

export function useMedicines(params: MedicineListParams) {
  return useQuery({
    queryKey: inventoryKeys.medicines(params),
    queryFn: () => fetchMedicines(params),
    placeholderData: keepPreviousData,
  });
}

export function useBatches(params: InventoryListParams) {
  return useQuery({
    queryKey: inventoryKeys.batches(params),
    queryFn: () => fetchBatches(params),
    placeholderData: keepPreviousData,
  });
}

export function useBatch(id: string) {
  return useQuery({ queryKey: inventoryKeys.batch(id), queryFn: () => fetchBatch(id) });
}
