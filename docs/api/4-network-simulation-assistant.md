# API contract §3 — network, simulations, assistant, audit and demo reset

Part of the frozen [API contract](../API_CONTRACT.md); conventions (§1) and the authorization boundary (§2) apply to every endpoint. Section numbers are unchanged.

## 3.13 Network / Digital Twin `[M8, P1]`

`GET /api/v1/network/overview` →
```ts
{ meta: AnalyticsMeta; coordinate_system: "schematic_normalised"; location_is_synthetic: true;
  nodes: { facility: FacilityRef; layout: { x: number; y: number } /* 0..1 */; latitude: number; longitude: number;
           has_cold_chain_storage: boolean; risk_counts: RiskCounts; expiry_at_risk_batches: number;
           surplus_medicine_count: number }[];
  edges: { route_id: UUID; from_facility_id: UUID; to_facility_id: UUID; transit_days: number;
           distance_km: number | null; cold_chain_capable: boolean; status: RouteStatus; is_synthetic: true }[];
  transfers: { transfer_id: UUID; proposal_code: string; donor_facility_id: UUID; recipient_facility_id: UUID;
               medicine: MedicineRef; status: TransferStatus; quantity: number }[] }  // proposed|approved|dispatched_simulated
```

## 3.14 Simulations `[M9, P1]`

`POST /api/v1/simulations/run` body `{ name: string /*3–120*/; horizon_days?: number; events: ScenarioEvent[] /*1–5*/ }`
```ts
type ScenarioEvent =
  | { type: "demand_surge"; facility_id: UUID; medicine_id: UUID; multiplier: number /*1.1–5.0*/ }
  | { type: "supplier_delay"; shipment_id: UUID; delay_days: number /*1–90*/ }
  | { type: "facility_outage"; facility_id: UUID }
  | { type: "batch_recall"; batch_id: UUID }
  | { type: "route_disruption"; route_id: UUID; mode: "unavailable" | "delay"; extra_days?: number /*1–30*/ };
```
→ 201 `ScenarioRun`. `GET /api/v1/simulations?page=` → `Page<ScenarioRunSummary>` · `GET /api/v1/simulations/{scenario_id}` → `ScenarioRun`
```ts
type ScenarioRunSummary = { id: UUID; name: string; as_of: ISODate; event_types: ScenarioEventType[];
                            created_source: CreatedSource; created_at: ISODateTime };
type ScenarioRun = ScenarioRunSummary & { events: ScenarioEvent[]; horizon_days: number; algorithm_version: string;
  snapshot_sha256: string; live_inventory_unchanged: true; simulation_label: "SIMULATION ONLY — live inventory unchanged" };
```
`GET /api/v1/simulations/{scenario_id}/comparison` →
```ts
{ meta: AnalyticsMeta;
  risk_counts: { baseline: RiskCounts; scenario: RiskCounts };
  per_medicine: { medicine: MedicineRef; baseline_unmet_units: number; scenario_unmet_units: number;
                  baseline_expiry_residual_units: number; scenario_expiry_residual_units: number;
                  baseline_procurement_units: number; scenario_procurement_units: number }[];
  facility_effects: { facility: FacilityRef; baseline: RiskCounts; scenario: RiskCounts }[];
  changed_pairs: { facility: FacilityRef; medicine: MedicineRef; baseline_risk: StockoutRiskLevel;
                   scenario_risk: StockoutRiskLevel; baseline_stockout_date: ISODate | null;
                   scenario_stockout_date: ISODate | null;
                   recommended_action: { type: "redistribution" | "procurement" | "none";
                                         donor: FacilityRef | null; quantity: number | null } }[] }
```
`POST /api/v1/simulations/{scenario_id}/proposals` `[P1]` `{ recipient_facility_id; medicine_id; donor_facility_id }` → 201 `TransferDetail` (T2 revalidated on live data; 422 if live data no longer supports it).

## 3.15 Assistant `[M10]`

`GET /api/v1/assistant/status` → `{ provider_status: "available" | "not_configured" | "error"; suggested_prompts: string[] }`
`POST /api/v1/assistant/chat` body `{ message: string /*1–1000*/; context?: { facility_id?: UUID; medicine_id?: UUID } }` →
```ts
{ mode: "llm" | "fallback"; provider_status: "available" | "not_configured" | "error";
  answer: string; intent: string | null;
  tool_calls: { tool: AssistantTool; input: Record<string, unknown>; output_summary: string }[];
  evidence: { label: string; value: string | number | null; entity_type: string; entity_id: UUID | null; as_of: ISODate }[];
  links: { label: string; path: string }[]; suggested_prompts: string[]; warnings: Warning[] }
type AssistantTool = "get_network_summary" | "get_stockout_risks" | "get_facility_inventory" | "get_expiry_risks"
  | "find_redistribution_options" | "compare_supply_strategies" | "get_procurement_plan"
  | "run_scenario_simulation" | "explain_recommendation";
```
No tool approves, rejects, dispatches, receives, cancels or writes inventory. 429 `RATE_LIMITED` (20 requests / 5 min / client IP).

## 3.16 Audit `[M7]`

`GET /api/v1/audit-logs?entity_type=&entity_id=&action=&actor_type=&from=&to=&page=&page_size=` → `Page<AuditLogEntry>` (newest first)
```ts
type AuditLogEntry = { id: UUID; actor_type: ActorType; actor_label: ActorLabel;
  actor_user_id: UUID | null; actor_role_code: string | null;
  scope_organization_ids: UUID[]; scope_facility_ids: UUID[];
  action: string; entity_type: string; entity_id: UUID | null;
  before_state: Record<string, unknown> | null; after_state: Record<string, unknown> | null;
  reason: string | null; created_at: ISODateTime };
```
Audit actions include `USER_ACTIVATED`, `USER_SIGNUP_REJECTED`, `USER_ROLE_CHANGED`, `USER_ROLE_REVOKED`, `USER_SUSPENDED`, `USER_DEACTIVATED`, `USER_PASSWORD_RESET`, `USER_FACILITY_MEMBERSHIP_ADDED` and `USER_FACILITY_MEMBERSHIP_REMOVED`, as well as `TRANSFER_PROPOSED`, `TRANSFER_APPROVED`, `TRANSFER_REJECTED`, `TRANSFER_CANCELLED`, `TRANSFER_DISPATCHED_SIMULATED`, `TRANSFER_RECEIVED_SIMULATED`, `RESERVATION_CREATED`, `RESERVATION_RELEASED`, `RESERVATION_CONSUMED`, `PROCUREMENT_PROPOSED`, `PROCUREMENT_APPROVED`, `PROCUREMENT_REJECTED`, `PROCUREMENT_CANCELLED`, `PROCUREMENT_ORDERED_SIMULATED`, `PROCUREMENT_RECEIVED_SIMULATED`, `BATCH_STATUS_CHANGED`, `SCENARIO_RUN_CREATED`, `DEMO_DATA_SEEDED` and `DEMO_DATA_RESET`. No write/delete endpoints exist.

## 3.17 Demo data reset `[M7]` (D-049)

`POST /api/v1/demo/reset` body `{ confirm: "RESET_DEMO_DATA" }` → `{ reset_at: ISODateTime; business_date: ISODate; message: string }`.
Requires `APP_MODE=demo` (403 `DEMO_ACTIONS_DISABLED` otherwise) and `APP_ENV != production`; any other `confirm` value → 422 `VALIDATION_ERROR`. Deletes all demo rows and re-runs the deterministic seed for the configured business date in one transaction, then writes `DEMO_DATA_RESET` (actor_type `system`). Scenario runs are removed with the rest of the demo data.
