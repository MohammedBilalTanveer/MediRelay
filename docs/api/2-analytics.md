# API contract §3 — dashboard, reference data, inventory and analytics

Part of the frozen [API contract](../API_CONTRACT.md); conventions (§1) and the authorization boundary (§2) apply to every endpoint. Section numbers are unchanged.

## 3.3 Dashboard `[M3 counts, M4/M5 risk fields]`

`GET /api/v1/dashboard/summary?facility_id=&region=`
```ts
{ meta: AnalyticsMeta;
  kpis: { facilities_monitored: number; medicines_tracked: number; stockout_risk_counts: RiskCounts;
          expiry_at_risk_batches: number; pending_transfer_approvals: number;
          pending_procurement_approvals: number; pending_approvals: number;
          transfers_in_transit: number };
  critical_items: StockoutRiskRow[];      // top 10 by S6 order
  facility_health: { facility: FacilityRef; risk_counts: RiskCounts }[];
  upcoming_expiry: ExpiryRiskRow[];       // top 10 by residual risk
  recent_activity: AuditLogEntry[] }      // 5 newest
```
No unit totals across medicines (C8).

**D-058 additive (upgrade U2):** optional `window_days` query param (`7 | 30 | 90`, default `30`;
anything else → 422) and four extra `kpis` fields. Existing fields are unchanged.
**D-063 additive:** `pending_approvals` is the backend-calculated sum of pending transfer and
procurement proposals in the requested scope. The individual counts remain available for detail;
the frontend does not calculate the combined operational KPI.
```ts
kpis: { /* …existing… */
  window_days: number;                       // echo of the applied window
  approved_transfers_in_window: number;      // transfers touching the scope (donor or recipient)
                                             // with status approved|dispatched|received and
                                             // reviewed_at date >= as_of - (window_days - 1)
                                             // (no upper bound: demo actions happen after the
                                             // fixed business date)
  demand_anomalies_in_window: number;        // anomaly rows (default detector settings) in scope
                                             // with date in [as_of - (window_days - 1), as_of]
                                             // (the default detector looks back 30 days, so
                                             // window_days=90 counts at most the last 30 days)
  procurement_actions: number }              // current recommendations in scope with
                                             // recommendation_status = order_recommended
```

## 3.3a Consumption trend `[D-058, upgrade U2]`

`GET /api/v1/consumption/trend?medicine_id=&facility_id=&region=&window_days=`
`medicine_id` is required (one medicine only, so quantities are never summed across medicines, C8).
`window_days` ∈ `7 | 30 | 90` (default `30`, else 422). Unknown medicine/facility → 404.
The window ends on the last day the forecast uses as history (the day before the business date)
and covers `window_days` consecutive days; every day appears once, oldest first.
```ts
{ meta: AnalyticsMeta;
  medicine: MedicineRef;
  unit: string;                       // medicine.base_unit
  window_days: number;
  start_date: ISODate; end_date: ISODate;
  facilities_in_scope: number;        // active + inactive facilities matching facility_id/region
  points: { date: ISODate;
            quantity: number | null;  // sum of reported quantities for that day; null when no
                                      // facility in scope reported (missing ≠ zero)
            facilities_reported: number;   // records with data_status <> 'missing'
            facilities_missing: number }[]; // in-scope facilities with no row or 'missing'
  total_reported_quantity: number;
  average_daily_quantity: number | null } // mean over days with quantity !== null, 2 dp
```

## 3.4 Facilities `[M3]`

`GET /api/v1/facilities?search=&facility_type=&status=&region=&page=&page_size=` → `Page<FacilitySummary>`
```ts
type FacilitySummary = FacilityRef & { region: string; priority_tier: number; has_cold_chain_storage: boolean;
  latitude: number; longitude: number; location_is_synthetic: true; risk_counts: RiskCounts | null };
```
`GET /api/v1/facilities/{facility_id}` → `FacilitySummary & { open_transfers_in: number; open_transfers_out: number; batch_count: number }`

`GET /api/v1/facilities/{facility_id}/inventory-summary` →
```ts
{ meta: AnalyticsMeta; facility: FacilityRef; items: {
    medicine: MedicineRef; on_hand_total: number; usable_quantity: number; reserved_quantity: number;
    usable_available_quantity: number; blocked_quantity: number; expired_quantity: number;
    batch_count: number; nearest_expiry: ISODate | null;
    days_of_cover: number | null; risk_level: StockoutRiskLevel }[] }
```

## 3.5 Medicines `[M3]`

`GET /api/v1/medicines?search=&is_active=&storage_requirement=&page=&page_size=` → `Page<Medicine>`
```ts
type Medicine = MedicineRef & { active_ingredient: string; units_per_pack: number | null; is_active: boolean };
```
`GET /api/v1/medicines/{medicine_id}` → `Medicine`

## 3.6 Inventory `[M3]`

`GET /api/v1/inventory?facility_id=&medicine_id=&status=&expiring_within_days=&search=&sort=&page=&page_size=`
`sort ∈ expires_on | -expires_on | batch_number | on_hand_quantity | -on_hand_quantity` (default `expires_on`). `search` matches batch number, medicine name/code, facility name/code.
→ `Page<BatchRow>`
```ts
type BatchRow = { id: UUID; facility: FacilityRef; medicine: MedicineRef; batch_number: string;
  manufactured_on: ISODate | null; expires_on: ISODate; days_to_expiry: number;
  on_hand_quantity: number; reserved_quantity: number; available_quantity: number;
  status: BatchStatus; is_usable: boolean; is_expired: boolean;
  storage_condition_status: string | null; source_reference: string | null /* D-040 */ };
```
`GET /api/v1/inventory/batches/{batch_id}` → `BatchRow & { fefo_position: number | null; reservations: Reservation[]; movements: Movement[] /* newest 50 */ }`
`fefo_position` is the 1-based position among currently usable batches for the same facility and
medicine, ordered by expiry then batch ID; `null` means the batch is not in the usable FEFO sequence.
```ts
type Reservation = { id: UUID; transfer_proposal_id: UUID; proposal_code: string; quantity: number;
                     status: ReservationStatus; created_at: ISODateTime; released_at: ISODateTime | null };
type Movement = { id: UUID; movement_type: MovementType; quantity_delta: number; reference_type: string | null;
                  reference_id: UUID | null; business_date: ISODate; created_at: ISODateTime; actor_label: ActorLabel | null };
```
`POST /api/v1/inventory/batches/{batch_id}/status` `[M5]` body `{ status: BatchStatus; reason: string /*3–500*/ }` → `BatchRow`. Audit `BATCH_STATUS_CHANGED`.

## 3.7 Forecasts `[M4]`

`GET /api/v1/forecasts/stockout?facility_id=&medicine_id=&risk_level=&data_quality_status=&horizon_days=30&page=&page_size=` → `AnalyticsPage<StockoutRiskRow>` (S6 order; risk and data-quality filters are applied before pagination)
```ts
type StockoutRiskRow = { facility: FacilityRef; medicine: MedicineRef; usable_available_quantity: number;
  adjusted_adc: number | null; days_of_cover: number | null; projected_stockout_date: ISODate | null;
  days_until_stockout: number | null; lead_time_days: number | null; lead_time_known: boolean;
  risk_level: StockoutRiskLevel; data_quality_status: DataQualityStatus; reason_codes: string[] };
```
`GET /api/v1/forecasts/stockout/{facility_id}/{medicine_id}?horizon_days=30` →
```ts
{ meta: AnalyticsMeta; facility: FacilityRef; medicine: MedicineRef;
  quantities: { on_hand_total; usable_quantity; reserved_quantity; usable_available_quantity;
                blocked_quantity; expired_quantity };                      // all numbers
  demand: { adc_7: number | null; adc_30: number | null; adc_90: number | null;
            observed_days_7: number; observed_days_30: number; observed_days_90: number;
            imputed_days_30: number; missing_days_30: number; completeness_30: number;
            adjusted_adc: number | null; method: "weighted_30_7" | "adc_30_only" | "adc_7_only" | "undefined";
            weights: { adc_30: number; adc_7: number } };
  history: { date: ISODate; quantity: number | null; data_status: ConsumptionDataStatus }[];   // 90 days
  projection: ProjectionDay[];
  inbound: InboundEvent[];
  days_of_cover: number | null; projected_stockout_date: ISODate | null; days_until_stockout: number | null;
  reorder_point: number | null; lead_time_days: number | null; lead_time_known: boolean;
  safety_buffer_days: number; horizon_days: number; effective_horizon_days: number;
  risk_level: StockoutRiskLevel; data_quality_status: DataQualityStatus; explanation: string }
type ProjectionDay = { date: ISODate; opening_available: number; arrivals: number; expired: number;
                       consumed: number; unmet: number; closing_available: number };   // 2 dp
type InboundEvent = { source_type: "supplier_shipment" | "transfer"; source_id: UUID; reference_code: string;
  quantity: number; expected_arrival_date: ISODate; status: string;
  classification: "confirmed" | "conditional" | "proposed" | "overdue"; counted: boolean };
```

## 3.8 Expiry `[M5]`

`GET /api/v1/expiry/risks?facility_id=&medicine_id=&window_days=90&risk_level=&assessment_status=&data_quality_status=&page=&page_size=` → `AnalyticsPage<ExpiryRiskRow>`
```ts
type ExpiryRiskRow = { batch_id: UUID; batch_number: string; facility: FacilityRef; medicine: MedicineRef;
  expires_on: ISODate; days_to_expiry: number; on_hand_quantity: number; reserved_quantity: number;
  available_quantity: number; adjusted_adc: number | null;
  projected_consumed_before_expiry: number | null; projected_residual_at_expiry: number | null;
  assessment_status: ExpiryAssessmentStatus; risk_level: ExpiryRiskLevel | null;
  recommended_action: ExpiryRecommendedAction;  // E7 (D-087)
  data_quality_status: DataQualityStatus; reason_codes: string[] };
```

## 3.9 Anomalies `[P1, M6+]`

`GET /api/v1/anomalies?facility_id=&medicine_id=&page=&page_size=` (DOMAIN_RULES §20) → `AnalyticsPage<{ facility; medicine; date: ISODate; observed_quantity: number; baseline_median: number; mad: number; robust_z: number; deviation_abs: number; deviation_pct: number | null; window_days: number; projected_stockout_date: ISODate | null; projected_stockout_date_without_anomalies: ISODate | null; reason_codes: string[] }>`

## 3.9a Forecast backtest `[P1, D-052]`

`GET /api/v1/forecasts/backtest?facility_id=&medicine_id=&page=&page_size=` (DOMAIN_RULES §21) →
```ts
{ meta: AnalyticsMeta; origins: ISODate[]; horizon_days: 7; excluded_pairs: number;
  methods: { method: "weighted_30_7" | "adc_30_only" | "adc_7_only"; mae: number | null; wape: number | null; evaluated_points: number }[];
  pairs: { facility: FacilityRef; medicine: MedicineRef; mae: number; wape: number | null; evaluated_points: number }[];  // weighted_30_7, WAPE desc (nulls last)
  total: number; page: number; page_size: number }
```

## 3.9b Resource equity `[P1, D-052]`

`GET /api/v1/network/equity?lookback_days=30` (DOMAIN_RULES §22) →
```ts
{ meta: AnalyticsMeta; lookback_days: number;
  facilities: { facility: FacilityRef; region: string; priority_tier: number; critical_pairs: number; high_pairs: number;
                share_of_network_critical_high_pct: number; transfers_received: number; transfers_sent: number;
                inbound_pending: number; underserved: boolean; reason_codes: string[] }[] }  // facility code order
```
