/** Inventory and analytics responses (API_CONTRACT §3.3, §3.6-§3.8, §3.16). */
import type {
  ActorType,
  BatchStatus,
  ConsumptionDataStatus,
  DataQualityStatus,
  ExpiryAssessmentStatus,
  ExpiryRecommendedAction,
  ExpiryRiskLevel,
  MovementType,
  ReservationStatus,
  StockoutRiskLevel,
} from './enums';
import type {
  AnalyticsMeta,
  FacilityRef,
  ISODate,
  ISODateTime,
  MedicineRef,
  Page,
  RiskCounts,
  UUID,
} from './common';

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
  actor_label: string | null; // static demo label, never a verified identity (D-044)
}

export interface BatchDetail extends BatchRow {
  fefo_position: number | null;
  reservations: Reservation[];
  movements: Movement[];
}

// --- Analytics (API_CONTRACT §3.3, §3.7, §3.8, §3.16) ---

export interface AnalyticsPage<T> extends Page<T> {
  meta: AnalyticsMeta;
}

export type AdcMethod = 'weighted_30_7' | 'adc_30_only' | 'adc_7_only' | 'undefined';
export type InboundSourceType = 'supplier_shipment' | 'transfer';
export type InboundClassification = 'confirmed' | 'conditional' | 'proposed' | 'overdue';

export interface StockoutRiskRow {
  facility: FacilityRef;
  medicine: MedicineRef;
  usable_available_quantity: number;
  adjusted_adc: number | null;
  days_of_cover: number | null;
  projected_stockout_date: ISODate | null;
  days_until_stockout: number | null;
  lead_time_days: number | null;
  lead_time_known: boolean;
  risk_level: StockoutRiskLevel;
  data_quality_status: DataQualityStatus;
  reason_codes: string[];
}

export interface StockoutQuantities {
  on_hand_total: number;
  usable_quantity: number;
  reserved_quantity: number;
  usable_available_quantity: number;
  blocked_quantity: number;
  expired_quantity: number;
}

export interface StockoutDemand {
  adc_7: number | null;
  adc_30: number | null;
  adc_90: number | null;
  observed_days_7: number;
  observed_days_30: number;
  observed_days_90: number;
  imputed_days_30: number;
  missing_days_30: number;
  completeness_30: number;
  adjusted_adc: number | null;
  method: AdcMethod;
  weights: { adc_30: number; adc_7: number };
}

export interface HistoryDay {
  date: ISODate;
  quantity: number | null;
  data_status: ConsumptionDataStatus;
}

export interface ProjectionDay {
  date: ISODate;
  opening_available: number;
  arrivals: number;
  expired: number;
  consumed: number;
  unmet: number;
  closing_available: number;
}

export interface InboundItem {
  source_type: InboundSourceType;
  source_id: UUID;
  reference_code: string;
  quantity: number;
  expected_arrival_date: ISODate;
  status: string;
  classification: InboundClassification;
  counted: boolean;
}

export interface StockoutForecastDetail {
  meta: AnalyticsMeta;
  facility: FacilityRef;
  medicine: MedicineRef;
  quantities: StockoutQuantities;
  demand: StockoutDemand;
  history: HistoryDay[];
  projection: ProjectionDay[];
  inbound: InboundItem[];
  days_of_cover: number | null;
  projected_stockout_date: ISODate | null;
  days_until_stockout: number | null;
  reorder_point: number | null;
  lead_time_days: number | null;
  lead_time_known: boolean;
  safety_buffer_days: number;
  horizon_days: number;
  effective_horizon_days: number;
  risk_level: StockoutRiskLevel;
  data_quality_status: DataQualityStatus;
  explanation: string;
}

export const EXPIRY_WINDOWS = [7, 30, 60, 90] as const;
export type ExpiryWindow = (typeof EXPIRY_WINDOWS)[number];

export interface ExpiryRiskRow {
  batch_id: UUID;
  batch_number: string;
  facility: FacilityRef;
  medicine: MedicineRef;
  expires_on: ISODate;
  days_to_expiry: number;
  on_hand_quantity: number;
  reserved_quantity: number;
  available_quantity: number;
  adjusted_adc: number | null;
  projected_consumed_before_expiry: number | null;
  projected_residual_at_expiry: number | null;
  assessment_status: ExpiryAssessmentStatus;
  risk_level: ExpiryRiskLevel | null;
  recommended_action: ExpiryRecommendedAction;
  data_quality_status: DataQualityStatus;
  reason_codes: string[];
}

export interface AuditLogEntry {
  id: UUID;
  actor_type: ActorType;
  actor_label: string;
  actor_user_id: UUID | null;
  actor_role_code: string | null;
  scope_organization_ids: UUID[];
  scope_facility_ids: UUID[];
  action: string;
  entity_type: string;
  entity_id: UUID | null;
  before_state: Record<string, unknown> | null;
  after_state: Record<string, unknown> | null;
  reason: string | null;
  created_at: ISODateTime;
}

export interface DashboardKpis {
  facilities_monitored: number;
  medicines_tracked: number;
  stockout_risk_counts: RiskCounts;
  expiry_at_risk_batches: number;
  pending_transfer_approvals: number;
  pending_procurement_approvals: number;
  pending_approvals: number;
  transfers_in_transit: number;
  /** D-058 additive fields (window from the `window_days` query param). */
  window_days: number;
  approved_transfers_in_window: number;
  demand_anomalies_in_window: number;
  procurement_actions: number;
}

export interface DashboardSummary {
  meta: AnalyticsMeta;
  kpis: DashboardKpis;
  critical_items: StockoutRiskRow[];
  facility_health: { facility: FacilityRef; risk_counts: RiskCounts }[];
  upcoming_expiry: ExpiryRiskRow[];
  recent_activity: AuditLogEntry[];
}
