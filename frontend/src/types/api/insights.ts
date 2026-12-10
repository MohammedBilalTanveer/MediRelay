/** Anomalies, backtest, equity, strategy comparison and Crisis Lab (API_CONTRACT §3.9, §3.10, §3.14). */
import type { CreatedSource, ScenarioEventType, StockoutRiskLevel, StrategyCode } from './enums';
import type {
  AnalyticsMeta,
  FacilityRef,
  ISODate,
  ISODateTime,
  MedicineRef,
  RiskCounts,
  UUID,
} from './common';
import type { RedistributionRecipient, SupplierRef } from './workflow';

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
