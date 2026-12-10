/** AI Copilot and consumption trend (API_CONTRACT §3.3a, §3.15). */
import type { AnalyticsMeta, ApiWarning, ISODate, MedicineRef, UUID } from './common';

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
