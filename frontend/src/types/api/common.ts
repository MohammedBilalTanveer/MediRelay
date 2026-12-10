/** Shared shapes, metadata, references, facilities and medicines (API_CONTRACT §1, §3.1, §3.4, §3.5). */
import type {
  FacilityStatus,
  FacilityType,
  ScenarioEventType,
  StockoutRiskLevel,
  StorageRequirement,
} from './enums';

// --- Shared shapes (API_CONTRACT §1) ---

export type UUID = string;
export type ISODate = string;
export type ISODateTime = string;

export interface ErrorResponse {
  error: { code: string; message: string; details: Record<string, unknown> };
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface ApiWarning {
  code: string;
  message: string;
}

export interface AnalyticsMeta {
  as_of: ISODate;
  algorithm_version: string;
  policy: Record<string, number | string | boolean>;
  assumptions: string[];
  limitations: string[];
  warnings: ApiWarning[];
  reason_codes: string[];
}

// --- Health and metadata (API_CONTRACT §3.1) ---

export interface HealthResponse {
  status: 'ok' | 'degraded';
  database: 'ok' | 'unavailable';
}

export interface MetaResponse {
  app_name: 'MediRelay Sentinel';
  version: string;
  demo_mode: boolean;
  app_mode: 'demo' | 'live' | 'readonly';
  app_data_mode: 'synthetic' | 'live';
  demo_actions_enabled: boolean;
  business_date: ISODate;
  business_date_fixed: boolean;
  ai_provider_status: 'available' | 'not_configured';
  supported_scenario_types: ScenarioEventType[];
  algorithm_versions: Record<string, string>;
  data_notice: string;
}

// --- Shared references (API_CONTRACT §1.3) ---

export interface FacilityRef {
  id: UUID;
  code: string;
  name: string;
  facility_type: FacilityType;
  status: FacilityStatus;
}

export interface MedicineRef {
  id: UUID;
  code: string;
  name: string;
  strength: string;
  dosage_form: string;
  route: string;
  base_unit: string;
  storage_requirement: StorageRequirement;
}

export interface RiskCounts {
  critical: number;
  high: number;
  medium: number;
  low: number;
  unknown: number;
}

// --- Facilities (API_CONTRACT §3.4) ---

export interface FacilitySummary extends FacilityRef {
  region: string;
  priority_tier: number;
  has_cold_chain_storage: boolean;
  latitude: number;
  longitude: number;
  location_is_synthetic: true;
  risk_counts: RiskCounts | null;
}

export interface FacilityDetail extends FacilitySummary {
  open_transfers_in: number;
  open_transfers_out: number;
  batch_count: number;
}

export interface FacilityInventoryItem {
  medicine: MedicineRef;
  on_hand_total: number;
  usable_quantity: number;
  reserved_quantity: number;
  usable_available_quantity: number;
  blocked_quantity: number;
  expired_quantity: number;
  batch_count: number;
  nearest_expiry: ISODate | null;
  days_of_cover: number | null;
  risk_level: StockoutRiskLevel;
}

export interface FacilityInventorySummary {
  meta: AnalyticsMeta;
  facility: FacilityRef;
  items: FacilityInventoryItem[];
}

// --- Medicines (API_CONTRACT §3.5) ---

export interface Medicine extends MedicineRef {
  active_ingredient: string;
  units_per_pack: number | null;
  is_active: boolean;
}
