/**
 * TypeScript mirror of the backend contract (docs/API_CONTRACT.md, docs/DOMAIN_RULES.md §1).
 * Lead-owned. Enum arrays are checked against DOMAIN_RULES.md by `api.contract.test.ts`.
 */

export const ROLES = ['regional_coordinator', 'facility_pharmacist', 'approver', 'admin'] as const;
export const FACILITY_TYPES = [
  'regional_hospital',
  'district_hospital',
  'community_health_centre',
  'primary_clinic',
  'central_store',
] as const;
export const FACILITY_STATUSES = ['active', 'temporarily_closed', 'inactive'] as const;
export const STORAGE_REQUIREMENTS = ['room_temperature', 'cold_chain'] as const;
export const BATCH_STATUSES = [
  'available',
  'quarantined',
  'recalled',
  'damaged',
  'blocked',
] as const;
export const CONSUMPTION_DATA_STATUSES = ['observed', 'imputed', 'missing'] as const;
export const SUPPLIER_STATUSES = ['active', 'inactive'] as const;
export const SHIPMENT_STATUSES = [
  'planned',
  'confirmed',
  'delayed',
  'received',
  'cancelled',
] as const;
export const ROUTE_STATUSES = ['available', 'unavailable'] as const;
export const RESERVATION_STATUSES = ['active', 'released', 'consumed'] as const;
export const TRANSFER_STATUSES = [
  'draft',
  'proposed',
  'approved',
  'rejected',
  'cancelled',
  'dispatched_simulated',
  'received_simulated',
] as const;
export const PROCUREMENT_STATUSES = [
  'proposed',
  'approved',
  'rejected',
  'cancelled',
  'ordered_simulated',
  'received_simulated',
] as const;
export const MOVEMENT_TYPES = [
  'opening_balance',
  'consumption',
  'transfer_dispatch',
  'transfer_receipt',
  'procurement_receipt',
  'stock_correction',
  'expiry_write_off',
] as const;
export const STOCKOUT_RISK_LEVELS = ['critical', 'high', 'medium', 'low', 'unknown'] as const;
export const DATA_QUALITY_STATUSES = ['sufficient', 'limited', 'insufficient'] as const;
export const EXPIRY_ASSESSMENT_STATUSES = [
  'assessed',
  'expired',
  'blocked',
  'expiry_unknown',
  'demand_unknown',
] as const;
export const EXPIRY_RISK_LEVELS = ['high', 'medium', 'low'] as const;
export const CANDIDATE_STATUSES = ['feasible', 'rejected'] as const;
export const PROCUREMENT_RECOMMENDATION_STATUSES = [
  'order_recommended',
  'no_order_needed',
  'not_computable',
] as const;
export const SCENARIO_EVENT_TYPES = [
  'demand_surge',
  'supplier_delay',
  'facility_outage',
  'batch_recall',
  'route_disruption',
] as const;
export const STRATEGY_CODES = [
  'A_SINGLE_DONOR',
  'B_MULTI_DONOR',
  'C_TRANSFER_PLUS_PROCUREMENT',
  'D_PROCUREMENT_ONLY',
] as const;

export type Role = (typeof ROLES)[number];
export type FacilityType = (typeof FACILITY_TYPES)[number];
export type FacilityStatus = (typeof FACILITY_STATUSES)[number];
export type StorageRequirement = (typeof STORAGE_REQUIREMENTS)[number];
export type BatchStatus = (typeof BATCH_STATUSES)[number];
export type ConsumptionDataStatus = (typeof CONSUMPTION_DATA_STATUSES)[number];
export type SupplierStatus = (typeof SUPPLIER_STATUSES)[number];
export type ShipmentStatus = (typeof SHIPMENT_STATUSES)[number];
export type RouteStatus = (typeof ROUTE_STATUSES)[number];
export type ReservationStatus = (typeof RESERVATION_STATUSES)[number];
export type TransferStatus = (typeof TRANSFER_STATUSES)[number];
export type ProcurementStatus = (typeof PROCUREMENT_STATUSES)[number];
export type MovementType = (typeof MOVEMENT_TYPES)[number];
export type StockoutRiskLevel = (typeof STOCKOUT_RISK_LEVELS)[number];
export type DataQualityStatus = (typeof DATA_QUALITY_STATUSES)[number];
export type ExpiryAssessmentStatus = (typeof EXPIRY_ASSESSMENT_STATUSES)[number];
export type ExpiryRiskLevel = (typeof EXPIRY_RISK_LEVELS)[number];
export type CandidateStatus = (typeof CANDIDATE_STATUSES)[number];
export type ProcurementRecommendationStatus = (typeof PROCUREMENT_RECOMMENDATION_STATUSES)[number];
export type ScenarioEventType = (typeof SCENARIO_EVENT_TYPES)[number];
export type StrategyCode = (typeof STRATEGY_CODES)[number];

/** Map of DOMAIN_RULES §1 enum names to their value arrays (used by the contract test). */
export const CONTRACT_ENUMS: Record<string, readonly string[]> = {
  role: ROLES,
  facility_type: FACILITY_TYPES,
  facility_status: FACILITY_STATUSES,
  storage_requirement: STORAGE_REQUIREMENTS,
  batch_status: BATCH_STATUSES,
  consumption_data_status: CONSUMPTION_DATA_STATUSES,
  supplier_status: SUPPLIER_STATUSES,
  shipment_status: SHIPMENT_STATUSES,
  route_status: ROUTE_STATUSES,
  reservation_status: RESERVATION_STATUSES,
  transfer_status: TRANSFER_STATUSES,
  procurement_status: PROCUREMENT_STATUSES,
  movement_type: MOVEMENT_TYPES,
  stockout_risk_level: STOCKOUT_RISK_LEVELS,
  data_quality_status: DATA_QUALITY_STATUSES,
  expiry_assessment_status: EXPIRY_ASSESSMENT_STATUSES,
  expiry_risk_level: EXPIRY_RISK_LEVELS,
  candidate_status: CANDIDATE_STATUSES,
  procurement_recommendation_status: PROCUREMENT_RECOMMENDATION_STATUSES,
  scenario_event_type: SCENARIO_EVENT_TYPES,
  strategy_code: STRATEGY_CODES,
};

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

export interface UserRef {
  id: UUID;
  display_name: string;
  role: Role;
}

export interface RiskCounts {
  critical: number;
  high: number;
  medium: number;
  low: number;
  unknown: number;
}

// --- Auth (API_CONTRACT §3.2) ---

export interface LoginRequest {
  email: string;
  password: string;
}

export interface CurrentUser {
  id: UUID;
  email: string;
  display_name: string;
  role: Role;
  facility: FacilityRef | null;
  permissions: string[];
}

export interface LoginResponse {
  access_token: string;
  token_type: 'bearer';
  expires_at: ISODateTime;
  user: CurrentUser;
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

// --- Inventory (API_CONTRACT §3.6) ---

export type BatchSort =
  'expires_on' | '-expires_on' | 'batch_number' | 'on_hand_quantity' | '-on_hand_quantity';

export interface BatchRow {
  id: UUID;
  facility: FacilityRef;
  medicine: MedicineRef;
  batch_number: string;
  manufactured_on: ISODate | null;
  expires_on: ISODate;
  days_to_expiry: number;
  on_hand_quantity: number;
  reserved_quantity: number;
  available_quantity: number;
  status: BatchStatus;
  is_usable: boolean;
  is_expired: boolean;
  storage_condition_status: string | null; // D-040
  source_reference: string | null; // D-040
}

export interface Reservation {
  id: UUID;
  transfer_proposal_id: UUID;
  proposal_code: string;
  quantity: number;
  status: ReservationStatus;
  created_at: ISODateTime;
  released_at: ISODateTime | null;
}

export interface Movement {
  id: UUID;
  movement_type: MovementType;
  quantity_delta: number;
  reference_type: string | null;
  reference_id: UUID | null;
  business_date: ISODate;
  created_at: ISODateTime;
  actor: UserRef | null;
}

export interface BatchDetail extends BatchRow {
  reservations: Reservation[];
  movements: Movement[];
}
