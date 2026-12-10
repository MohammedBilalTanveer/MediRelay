/** Recommendations and simulated workflows (API_CONTRACT §3.6, §3.10-§3.12, §3.17). */
import type {
  BatchStatus,
  CandidateStatus,
  CreatedSource,
  ProcurementRecommendationStatus,
  ProcurementStatus,
  TransferStatus,
} from './enums';
import type {
  AnalyticsMeta,
  ApiWarning,
  FacilityRef,
  ISODate,
  ISODateTime,
  MedicineRef,
  UUID,
} from './common';
import type { AuditLogEntry, BatchRow, Reservation } from './analytics';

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
