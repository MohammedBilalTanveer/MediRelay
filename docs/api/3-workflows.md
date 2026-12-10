# API contract §3 — redistribution, transfers and procurement

Part of the frozen [API contract](../API_CONTRACT.md); conventions (§1) and the authorization boundary (§2) apply to every endpoint. Section numbers are unchanged.

## 3.10 Redistribution `[M6]`

`GET /api/v1/redistribution/options?recipient_facility_id=&medicine_id=&horizon_days=30` →
```ts
{ meta: AnalyticsMeta;
  recipient: { facility: FacilityRef; medicine: MedicineRef; usable_available_quantity: number;
               adjusted_adc: number | null; projected_stockout_date: ISODate | null;
               recipient_gap: number; horizon_days: number };
  candidates: DonorCandidate[] }      // R7 order
type DonorCandidate = { donor: FacilityRef; status: "feasible" | "rejected"; is_preventive: boolean;
  transfer_quantity: number; route_id: UUID | null; estimated_transport_days: number | null;
  estimated_arrival_date: ISODate | null;
  batches: { batch_id: UUID; batch_number: string; expires_on: ISODate; available_quantity: number;
             absorbable_units: number; quantity: number }[];
  donor_usable_available_before: number; donor_protected_quantity: number | null; donor_surplus: number;
  donor_usable_available_after: number; units_rescued_from_expiry: number;
  reason_codes: string[]; warnings: Warning[] };
```
`GET /api/v1/redistribution/recipient-options?batch_id=&horizon_days=30` (R8) →
`{ meta; batch: BatchRow; candidates: { recipient: FacilityRef; status: CandidateStatus; is_preventive: boolean; transfer_quantity: number; estimated_arrival_date: ISODate | null; absorbable_units: number; recipient_gap: number; reason_codes: string[] }[] }`

`POST /api/v1/redistribution/optimise` `[P1 baseline, M6]` body `{ recipient_facility_id: UUID; medicine_id: UUID; horizon_days?: number }` →
```ts
{ meta: AnalyticsMeta; recipient: /* as in options */;
  plans: { code: StrategyCode; label: string; feasible: boolean;
           transfers: { donor: FacilityRef; quantity: number; estimated_arrival_date: ISODate;
                        batches: { batch_id: UUID; batch_number: string; quantity: number }[] }[];
           total_transfer_units: number; donors_used: number; latest_arrival_date: ISODate | null;
           procurement: { raw_quantity: number; suggested_quantity: number; supplier: { id; code; name } | null;
                          estimated_arrival_date: ISODate | null } | null;
           projected_unmet_units_after: number; expiry_units_rescued: number; is_preventive: boolean;
           reason_codes: string[] }[];
  recommended_plan_code: StrategyCode | null;   // null only when no plan is feasible (D-053)
  solver: { type: "deterministic_baseline"; status: "completed" } }
```

## 3.11 Transfers `[M7]` (`GET` list/detail from M6 for proposals)

`POST /api/v1/transfers` body
`{ donor_facility_id: UUID; recipient_facility_id: UUID; medicine_id: UUID; horizon_days?: number; items: { inventory_batch_id: UUID; quantity: number /*≥1*/ }[] /*1–10*/; notes?: string /*≤500*/ }`
→ 201 `TransferDetail`; 422 `PROPOSAL_VALIDATION_FAILED`.

`GET /api/v1/transfers?status=&facility_id=&medicine_id=&page=&page_size=` → `Page<TransferSummary>`
```ts
type TransferSummary = { id: UUID; proposal_code: string; donor: FacilityRef; recipient: FacilityRef;
  medicine: MedicineRef; status: TransferStatus; proposed_quantity: number;
  estimated_transport_days: number; proposed_arrival_date: ISODate; expected_arrival_date: ISODate | null;
  created_source: CreatedSource; created_at: ISODateTime; created_by_user_id: UUID | null;
  reviewed_by_label: ActorLabel | null; reviewed_by_user_id: UUID | null; reviewed_at: ISODateTime | null;
  dispatched_by_user_id: UUID | null; received_by_user_id: UUID | null };
type TransferDetail = TransferSummary & {
  items: { id: UUID; inventory_batch_id: UUID; batch_number: string; quantity: number; expiry_date_at_proposal: ISODate }[];
  decision_summary: string; evidence: DonorCandidate | SeededEvidence; algorithm_version: string; notes: string | null;
  reservations: Reservation[]; history: AuditLogEntry[];
  revalidation: { checked_at: ISODateTime; passed: boolean; reason_codes: string[] } | null };  // fresh for proposed/approved
// D-059: seeded history records (created_source = "seed") were not produced by the redistribution
// engine, so their evidence is only a labelled note, never candidate figures.
type SeededEvidence = { seeded: true; note: string };
```
`POST /api/v1/transfers/{id}/approve` `{ comment?: string }` · `/reject` `{ reason }` · `/cancel` `{ reason }` · `/dispatch-simulated` `{}` · `/receive-simulated` `{}` → `TransferDetail`. Errors per §1.1 and T1–T7.

## 3.12 Procurement `[M6 recommendations, M7 workflow]`

`GET /api/v1/procurement/recommendations?facility_id=&medicine_id=&recommendation_status=&supplier=&region=&search=&page=&page_size=` → `AnalyticsPage<ProcurementRecommendation>`
`supplier` is a case-insensitive substring match on supplier code/name; `region` is an exact,
case-insensitive facility-region match; `search` is a case-insensitive substring match across
facility, medicine, region and supplier identifiers/names. All filters combine before pagination;
totals reflect the filtered result set.
```ts
type ProcurementRecommendation = { facility: FacilityRef; medicine: MedicineRef;
  recommendation_status: ProcurementRecommendationStatus;
  lead_time_days: number | null; lead_time_known: boolean; review_period_days: number; planning_horizon_days: number;
  adjusted_adc: number | null; forecast_demand: number | null; safety_stock: number | null; target_stock: number | null;
  usable_available_quantity: number; qualifying_inbound_quantity: number; projected_expiry_loss: number | null;
  net_requirement: number | null; conditional_inbound_quantity: number; net_requirement_if_conditional_received: number | null;
  supplier: { id: UUID; code: string; name: string } | null; pack_size: number | null; minimum_order_quantity: number | null;
  suggested_order_quantity: number | null; estimated_arrival_date: ISODate | null;
  projected_stockout_date: ISODate | null; stockout_before_supplier_arrival: boolean;
  reason_codes: string[]; warnings: Warning[] };
```
`POST /api/v1/procurement/proposals` `{ facility_id; medicine_id; quantity: number /*≥1*/; supplier_id?: UUID; justification?: string }` → 201 `ProcurementProposal`
`GET /api/v1/procurement/proposals?status=&facility_id=&page=&page_size=` → `Page<ProcurementProposal>` · `GET /api/v1/procurement/proposals/{id}`
```ts
type ProcurementProposal = { id: UUID; proposal_code: string; facility: FacilityRef; medicine: MedicineRef;
  status: ProcurementStatus; requested_quantity: number; recommended_quantity: number | null;
  supplier: { id; code; name } | null; estimated_lead_time_days: number | null; reason_summary: string;
  evidence: ProcurementRecommendation; shipment_id: UUID | null;
  created_source: CreatedSource; created_at: ISODateTime; created_by_user_id: UUID | null;
  reviewed_by_label: ActorLabel | null; reviewed_by_user_id: UUID | null; reviewed_at: ISODateTime | null;
  ordered_by_user_id: UUID | null; received_by_user_id: UUID | null;
  history: AuditLogEntry[] };
```
`POST /api/v1/procurement/{proposal_id}/approve` `{ comment? }` · `/reject` `{ reason }` · `/cancel` `{ reason }` · `/order-simulated` `{}` · `/receive-simulated` `{ batch_number; expires_on; manufactured_on? }` → `ProcurementProposal`
