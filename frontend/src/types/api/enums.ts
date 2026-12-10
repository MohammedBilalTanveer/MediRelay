/** Canonical enums (DOMAIN_RULES §1) and the CONTRACT_ENUMS index checked by api.contract.test.ts. */

export const ACTOR_TYPES = ['demo_operator', 'system', 'seed'] as const;
export const CREATED_SOURCES = ['demo_ui', 'assistant_read_only', 'seed'] as const;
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
export const EXPIRY_RECOMMENDED_ACTIONS = [
  'keep_segregated',
  'write_off',
  'verify_expiry_date',
  'review_demand_data',
  'find_recipient',
  'prepare_write_off',
  'continue_fefo_use',
] as const;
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

export type ActorType = (typeof ACTOR_TYPES)[number];
export type CreatedSource = (typeof CREATED_SOURCES)[number];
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
export type ExpiryRecommendedAction = (typeof EXPIRY_RECOMMENDED_ACTIONS)[number];
export type CandidateStatus = (typeof CANDIDATE_STATUSES)[number];
export type ProcurementRecommendationStatus = (typeof PROCUREMENT_RECOMMENDATION_STATUSES)[number];
export type ScenarioEventType = (typeof SCENARIO_EVENT_TYPES)[number];
export type StrategyCode = (typeof STRATEGY_CODES)[number];

export interface AuthUser {
  id: string;
  email: string;
  display_name: string;
  status: string;
  must_change_password: boolean;
  organization_ids: string[];
  facility_ids: string[];
  roles: string[];
  permissions: string[];
}

export interface AuthMeResponse {
  user: AuthUser;
  csrf_token: string;
}

export interface AuthSession {
  id: string;
  is_current: boolean;
  created_at: string;
  last_seen_at: string;
  idle_expires_at: string;
  absolute_expires_at: string;
  user_agent_summary: string | null;
}

/** Map of DOMAIN_RULES §1 enum names to their value arrays (used by the contract test). */
export const CONTRACT_ENUMS: Record<string, readonly string[]> = {
  actor_type: ACTOR_TYPES,
  created_source: CREATED_SOURCES,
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
  expiry_recommended_action: EXPIRY_RECOMMENDED_ACTIONS,
  candidate_status: CANDIDATE_STATUSES,
  procurement_recommendation_status: PROCUREMENT_RECOMMENDATION_STATUSES,
  scenario_event_type: SCENARIO_EVENT_TYPES,
  strategy_code: STRATEGY_CODES,
};
