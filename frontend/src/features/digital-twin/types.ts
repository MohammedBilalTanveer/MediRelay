/** Network overview contract (API_CONTRACT §3.13). Mirrors backend/app/schemas/network.py. */
import type {
  AnalyticsMeta,
  FacilityRef,
  MedicineRef,
  RiskCounts,
  TransferStatus,
  UUID,
} from '../../types/api';

export interface NetworkNode {
  facility: FacilityRef;
  layout: { x: number; y: number };
  latitude: number;
  longitude: number;
  has_cold_chain_storage: boolean;
  risk_counts: RiskCounts;
  expiry_at_risk_batches: number;
  surplus_medicine_count: number;
}

export interface NetworkEdge {
  route_id: UUID;
  from_facility_id: UUID;
  to_facility_id: UUID;
  transit_days: number;
  distance_km: number | null;
  cold_chain_capable: boolean;
  status: 'available' | 'unavailable';
  is_synthetic: true;
}

export interface NetworkTransfer {
  transfer_id: UUID;
  proposal_code: string;
  donor_facility_id: UUID;
  recipient_facility_id: UUID;
  medicine: MedicineRef;
  status: TransferStatus;
  quantity: number;
}

export interface NetworkOverview {
  meta: AnalyticsMeta;
  coordinate_system: 'schematic_normalised';
  location_is_synthetic: true;
  nodes: NetworkNode[];
  edges: NetworkEdge[];
  transfers: NetworkTransfer[];
}
