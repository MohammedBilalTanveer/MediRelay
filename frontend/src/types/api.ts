/**
 * TypeScript mirror of the backend contract (docs/API_CONTRACT.md, docs/DOMAIN_RULES.md §1).
 * Lead-owned. Enum arrays are checked against DOMAIN_RULES.md by `api.contract.test.ts`.
 */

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

// --- Redistribution and procurement recommendations (API_CONTRACT §3.10, §3.12) ---

export interface RedistributionRecipient {
  facility: FacilityRef;
  medicine: MedicineRef;
  usable_available_quantity: number;
  adjusted_adc: number | null;
  projected_stockout_date: ISODate | null;
  recipient_gap: number;
  horizon_days: number;
}

export interface CandidateBatch {
  batch_id: UUID;
  batch_number: string;
  expires_on: ISODate;
  available_quantity: number;
  absorbable_units: number;
  quantity: number;
}

export interface DonorCandidate {
  donor: FacilityRef;
  status: CandidateStatus;
  is_preventive: boolean;
  transfer_quantity: number;
  route_id: UUID | null;
  estimated_transport_days: number | null;
  estimated_arrival_date: ISODate | null;
  batches: CandidateBatch[];
  donor_usable_available_before: number;
  donor_protected_quantity: number | null;
  donor_surplus: number;
  donor_usable_available_after: number;
  units_rescued_from_expiry: number;
  reason_codes: string[];
  warnings: ApiWarning[];
}

export interface RedistributionOptions {
  meta: AnalyticsMeta;
  recipient: RedistributionRecipient;
  candidates: DonorCandidate[];
}

export interface RecipientCandidate {
  recipient: FacilityRef;
  status: CandidateStatus;
  is_preventive: boolean;
  transfer_quantity: number;
  estimated_arrival_date: ISODate | null;
  absorbable_units: number;
  recipient_gap: number;
  reason_codes: string[];
}

export interface RecipientOptions {
  meta: AnalyticsMeta;
  batch: BatchRow;
  candidates: RecipientCandidate[];
}

export interface SupplierRef {
  id: UUID;
  code: string;
  name: string;
}

export interface ProcurementRecommendation {
  facility: FacilityRef;
  medicine: MedicineRef;
  recommendation_status: ProcurementRecommendationStatus;
  lead_time_days: number | null;
  lead_time_known: boolean;
  review_period_days: number;
  planning_horizon_days: number;
  adjusted_adc: number | null;
  forecast_demand: number | null;
  safety_stock: number | null;
  target_stock: number | null;
  usable_available_quantity: number;
  qualifying_inbound_quantity: number;
  projected_expiry_loss: number | null;
  net_requirement: number | null;
  conditional_inbound_quantity: number;
  net_requirement_if_conditional_received: number | null;
  supplier: SupplierRef | null;
  pack_size: number | null;
  minimum_order_quantity: number | null;
  suggested_order_quantity: number | null;
  estimated_arrival_date: ISODate | null;
  projected_stockout_date: ISODate | null;
  stockout_before_supplier_arrival: boolean;
  reason_codes: string[];
  warnings: ApiWarning[];
}

// --- Workflow: transfers, procurement proposals, batch status, demo reset (API_CONTRACT §3.6, §3.11, §3.12, §3.17) ---

export interface TransferSummary {
  id: UUID;
  proposal_code: string;
  donor: FacilityRef;
  recipient: FacilityRef;
  medicine: MedicineRef;
  status: TransferStatus;
  proposed_quantity: number;
  estimated_transport_days: number;
  proposed_arrival_date: ISODate;
  expected_arrival_date: ISODate | null;
  created_source: CreatedSource;
  created_at: ISODateTime;
  created_by_user_id: UUID | null;
  reviewed_by_label: string | null;
  reviewed_by_user_id: UUID | null;
  reviewed_at: ISODateTime | null;
  dispatched_by_user_id: UUID | null;
  received_by_user_id: UUID | null;
}

export interface TransferItem {
  id: UUID;
  inventory_batch_id: UUID;
  batch_number: string;
  quantity: number;
  expiry_date_at_proposal: ISODate;
}

export interface TransferRevalidation {
  checked_at: ISODateTime;
  passed: boolean;
  reason_codes: string[];
}

/** D-059: evidence of seeded history transfers (not produced by the redistribution engine). */
export interface SeededEvidence {
  seeded: true;
  note: string;
}

export interface TransferDetail extends TransferSummary {
  items: TransferItem[];
  decision_summary: string;
  evidence: DonorCandidate | SeededEvidence;
  algorithm_version: string;
  notes: string | null;
  status_reason: string | null;
  reservations: Reservation[];
  history: AuditLogEntry[];
  revalidation: TransferRevalidation | null;
}

export interface TransferCreateRequest {
  donor_facility_id: UUID;
  recipient_facility_id: UUID;
  medicine_id: UUID;
  horizon_days?: number;
  items: { inventory_batch_id: UUID; quantity: number }[];
  notes?: string;
}

export type TransferAction =
  'approve' | 'reject' | 'cancel' | 'dispatch-simulated' | 'receive-simulated';

export interface ProcurementProposal {
  id: UUID;
  proposal_code: string;
  facility: FacilityRef;
  medicine: MedicineRef;
  status: ProcurementStatus;
  requested_quantity: number;
  recommended_quantity: number | null;
  supplier: SupplierRef | null;
  estimated_lead_time_days: number | null;
  reason_summary: string;
  evidence: ProcurementRecommendation;
  shipment_id: UUID | null;
  created_source: CreatedSource;
  created_at: ISODateTime;
  created_by_user_id: UUID | null;
  reviewed_by_label: string | null;
  reviewed_by_user_id: UUID | null;
  reviewed_at: ISODateTime | null;
  ordered_by_user_id: UUID | null;
  received_by_user_id: UUID | null;
  status_reason: string | null;
  history: AuditLogEntry[];
}

export interface ProcurementProposalCreate {
  facility_id: UUID;
  medicine_id: UUID;
  quantity: number;
  supplier_id?: UUID;
  justification?: string;
}

export interface ProcurementReceiveRequest {
  batch_number: string;
  expires_on: ISODate;
  manufactured_on?: ISODate;
}

export type ProcurementAction =
  'approve' | 'reject' | 'cancel' | 'order-simulated' | 'receive-simulated';

export interface BatchStatusChangeRequest {
  status: BatchStatus;
  reason: string;
}

export interface DemoResetResponse {
  reset_at: ISODateTime;
  business_date: ISODate;
  message: string;
}

// --- Anomalies, backtest, equity, strategy comparison (API_CONTRACT §3.9–§3.10) ---

export interface AnomalyRow {
  facility: FacilityRef;
  medicine: MedicineRef;
  date: ISODate;
  observed_quantity: number;
  baseline_median: number;
  mad: number;
  robust_z: number;
  deviation_abs: number;
  deviation_pct: number | null;
  window_days: number;
  projected_stockout_date: ISODate | null;
  projected_stockout_date_without_anomalies: ISODate | null;
  reason_codes: string[];
}

export type BacktestMethodCode = 'weighted_30_7' | 'adc_30_only' | 'adc_7_only';

export interface BacktestMethod {
  method: BacktestMethodCode;
  mae: number | null;
  wape: number | null;
  evaluated_points: number;
}

export interface BacktestPair {
  facility: FacilityRef;
  medicine: MedicineRef;
  mae: number;
  wape: number | null;
  evaluated_points: number;
}

export interface BacktestResponse {
  meta: AnalyticsMeta;
  origins: ISODate[];
  horizon_days: number;
  excluded_pairs: number;
  methods: BacktestMethod[];
  pairs: BacktestPair[];
  total: number;
  page: number;
  page_size: number;
}

export interface EquityFacility {
  facility: FacilityRef;
  region: string;
  priority_tier: number;
  critical_pairs: number;
  high_pairs: number;
  share_of_network_critical_high_pct: number;
  transfers_received: number;
  transfers_sent: number;
  inbound_pending: number;
  underserved: boolean;
  reason_codes: string[];
}

export interface EquityResponse {
  meta: AnalyticsMeta;
  lookback_days: number;
  facilities: EquityFacility[];
}

export interface StrategyTransfer {
  donor: FacilityRef;
  quantity: number;
  estimated_arrival_date: ISODate;
  batches: { batch_id: UUID; batch_number: string; quantity: number }[];
}

export interface StrategyProcurement {
  raw_quantity: number;
  suggested_quantity: number;
  supplier: SupplierRef | null;
  estimated_arrival_date: ISODate | null;
}

export interface StrategyPlan {
  code: StrategyCode;
  label: string;
  feasible: boolean;
  transfers: StrategyTransfer[];
  total_transfer_units: number;
  donors_used: number;
  latest_arrival_date: ISODate | null;
  procurement: StrategyProcurement | null;
  projected_unmet_units_after: number;
  expiry_units_rescued: number;
  is_preventive: boolean;
  reason_codes: string[];
}

export interface StrategyComparison {
  meta: AnalyticsMeta;
  recipient: RedistributionRecipient;
  plans: StrategyPlan[];
  recommended_plan_code: StrategyCode | null;
  solver: { type: 'deterministic_baseline'; status: 'completed' };
}

// --- Simulations / Crisis Lab (API_CONTRACT §3.14, D-054) ---

export const SIMULATION_LABEL = 'SIMULATION ONLY — live inventory unchanged';

export type ScenarioEvent =
  | { type: 'demand_surge'; facility_id: UUID; medicine_id: UUID; multiplier: number }
  | { type: 'supplier_delay'; shipment_id: UUID; delay_days: number }
  | { type: 'facility_outage'; facility_id: UUID }
  | { type: 'batch_recall'; batch_id: UUID }
  | {
      type: 'route_disruption';
      route_id: UUID;
      mode: 'unavailable' | 'delay';
      extra_days?: number | null;
    };

export interface ScenarioRunCreate {
  name: string;
  horizon_days?: number;
  events: ScenarioEvent[];
}

export interface ScenarioRunSummary {
  id: UUID;
  name: string;
  as_of: ISODate;
  event_types: ScenarioEventType[];
  created_source: CreatedSource;
  created_at: ISODateTime;
}

export interface ScenarioRun extends ScenarioRunSummary {
  events: ScenarioEvent[];
  horizon_days: number;
  algorithm_version: string;
  snapshot_sha256: string;
  results_sha256: string;
  live_inventory_unchanged: true;
  simulation_label: typeof SIMULATION_LABEL;
}

export interface ScenarioRecommendedAction {
  type: 'redistribution' | 'procurement' | 'none';
  donor: FacilityRef | null;
  quantity: number | null;
}

export interface ScenarioChangedPair {
  facility: FacilityRef;
  medicine: MedicineRef;
  baseline_risk: StockoutRiskLevel;
  scenario_risk: StockoutRiskLevel;
  baseline_stockout_date: ISODate | null;
  scenario_stockout_date: ISODate | null;
  recommended_action: ScenarioRecommendedAction;
  baseline_recommended_action: ScenarioRecommendedAction;
  baseline_days_of_cover: number | null;
  scenario_days_of_cover: number | null;
  baseline_unmet_units: number;
  scenario_unmet_units: number;
  baseline_expiry_residual_units: number;
  scenario_expiry_residual_units: number;
}

export interface ScenarioPerMedicine {
  medicine: MedicineRef;
  baseline_unmet_units: number;
  scenario_unmet_units: number;
  baseline_expiry_residual_units: number;
  scenario_expiry_residual_units: number;
  baseline_procurement_units: number;
  scenario_procurement_units: number;
}

export interface ScenarioComparison {
  meta: AnalyticsMeta;
  simulation_label: typeof SIMULATION_LABEL;
  summary: { pairs_evaluated: number; changed_pairs: number; newly_critical_or_high: number };
  risk_counts: { baseline: RiskCounts; scenario: RiskCounts };
  per_medicine: ScenarioPerMedicine[];
  facility_effects: { facility: FacilityRef; baseline: RiskCounts; scenario: RiskCounts }[];
  changed_pairs: ScenarioChangedPair[];
}

export interface ScenarioProposalCreate {
  recipient_facility_id: UUID;
  medicine_id: UUID;
  donor_facility_id: UUID;
}

// --- AI Copilot (API_CONTRACT §3.15, D-056/D-057) ---------------------------------------

export type AssistantProviderStatus = 'available' | 'not_configured' | 'error';
export type AssistantTool =
  | 'get_network_summary'
  | 'get_stockout_risks'
  | 'get_facility_inventory'
  | 'get_expiry_risks'
  | 'find_redistribution_options'
  | 'compare_supply_strategies'
  | 'get_procurement_plan'
  | 'run_scenario_simulation'
  | 'explain_recommendation';

export const ASSISTANT_MESSAGE_MAX = 1000;

export interface AssistantContext {
  facility_id?: UUID | null;
  medicine_id?: UUID | null;
}

export interface AssistantChatRequest {
  message: string;
  context?: AssistantContext | null;
}

export interface AssistantStatus {
  provider_status: AssistantProviderStatus;
  suggested_prompts: string[];
}

export interface AssistantToolCall {
  tool: AssistantTool;
  input: Record<string, unknown>;
  output_summary: string;
}

export interface AssistantEvidence {
  label: string;
  value: string | number | null;
  entity_type: string;
  entity_id: UUID | null;
  as_of: ISODate;
}

export interface AssistantLink {
  label: string;
  path: string;
}

export interface AssistantChatResponse {
  mode: 'llm' | 'fallback';
  provider_status: AssistantProviderStatus;
  answer: string;
  intent: string | null;
  tool_calls: AssistantToolCall[];
  evidence: AssistantEvidence[];
  links: AssistantLink[];
  suggested_prompts: string[];
  warnings: ApiWarning[];
}

// --- Consumption trend (API_CONTRACT §3.3a, D-058) ----------------------------------------

export type TrendWindowDays = 7 | 30 | 90;
export const TREND_WINDOWS: readonly TrendWindowDays[] = [7, 30, 90];

export interface ConsumptionTrendPoint {
  date: ISODate;
  /** null = no facility in scope reported that day (missing, not zero). */
  quantity: number | null;
  facilities_reported: number;
  facilities_missing: number;
}

export interface ConsumptionTrend {
  meta: AnalyticsMeta;
  medicine: MedicineRef;
  unit: string;
  window_days: number;
  start_date: ISODate;
  end_date: ISODate;
  facilities_in_scope: number;
  points: ConsumptionTrendPoint[];
  total_reported_quantity: number;
  average_daily_quantity: number | null;
}
