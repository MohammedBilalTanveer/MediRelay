import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
  type QueryClient,
} from '@tanstack/react-query';

import type {
  AuditLogEntry,
  BatchRow,
  BatchStatusChangeRequest,
  DemoResetResponse,
  Page,
  ProcurementAction,
  ProcurementProposal,
  ProcurementProposalCreate,
  ProcurementReceiveRequest,
  ProcurementStatus,
  TransferAction,
  TransferCreateRequest,
  TransferDetail,
  TransferStatus,
  TransferSummary,
} from '../../types/api';
import { apiRequest } from './client';
import { buildQuery } from './inventory';

export interface TransferListParams {
  status?: TransferStatus | '';
  facility_id?: string;
  medicine_id?: string;
  page?: number;
  page_size?: number;
}

export interface ProposalListParams {
  status?: ProcurementStatus | '';
  facility_id?: string;
  page?: number;
  page_size?: number;
}

export interface AuditListParams {
  entity_type?: string;
  entity_id?: string;
  action?: string;
  actor_type?: string;
  from?: string;
  to?: string;
  page?: number;
  page_size?: number;
}

/** Body for a transfer/procurement action (only the fields that action takes). */
export type ActionBody = { comment?: string; reason?: string } | ProcurementReceiveRequest;

export const workflowKeys = {
  transfers: (params: TransferListParams) => ['transfers', 'list', params] as const,
  transfer: (id: string) => ['transfers', 'detail', id] as const,
  proposals: (params: ProposalListParams) => ['procurement', 'proposals', params] as const,
  proposal: (id: string) => ['procurement', 'proposal', id] as const,
  audit: (params: AuditListParams) => ['audit', 'list', params] as const,
};

/** Query-key prefixes whose data can change after any demo action (plan §9.1). */
const AFFECTED_PREFIXES = [
  'transfers',
  'procurement',
  'inventory',
  'facilities',
  'forecasts',
  'expiry',
  'dashboard',
  'redistribution',
  'network',
  'audit',
] as const;

export function invalidateAffected(queryClient: QueryClient): Promise<void> {
  return Promise.all(
    AFFECTED_PREFIXES.map((prefix) => queryClient.invalidateQueries({ queryKey: [prefix] })),
  ).then(() => undefined);
}

const enc = encodeURIComponent;

export function fetchTransfers(params: TransferListParams): Promise<Page<TransferSummary>> {
  return apiRequest(`/api/v1/transfers${buildQuery({ ...params })}`);
}
export function fetchTransfer(id: string): Promise<TransferDetail> {
  return apiRequest(`/api/v1/transfers/${enc(id)}`);
}
export function fetchProposals(params: ProposalListParams): Promise<Page<ProcurementProposal>> {
  return apiRequest(`/api/v1/procurement/proposals${buildQuery({ ...params })}`);
}
export function fetchProposal(id: string): Promise<ProcurementProposal> {
  return apiRequest(`/api/v1/procurement/proposals/${enc(id)}`);
}
export function fetchAuditLogs(params: AuditListParams): Promise<Page<AuditLogEntry>> {
  return apiRequest(`/api/v1/audit-logs${buildQuery({ ...params })}`);
}

export function createTransfer(body: TransferCreateRequest): Promise<TransferDetail> {
  return apiRequest('/api/v1/transfers', { method: 'POST', json: body });
}
export function transferAction(
  id: string,
  action: TransferAction,
  body: ActionBody = {},
): Promise<TransferDetail> {
  return apiRequest(`/api/v1/transfers/${enc(id)}/${action}`, { method: 'POST', json: body });
}
export function createProposal(body: ProcurementProposalCreate): Promise<ProcurementProposal> {
  return apiRequest('/api/v1/procurement/proposals', { method: 'POST', json: body });
}
export function proposalAction(
  id: string,
  action: ProcurementAction,
  body: ActionBody = {},
): Promise<ProcurementProposal> {
  return apiRequest(`/api/v1/procurement/${enc(id)}/${action}`, { method: 'POST', json: body });
}
export function changeBatchStatus(id: string, body: BatchStatusChangeRequest): Promise<BatchRow> {
  return apiRequest(`/api/v1/inventory/batches/${enc(id)}/status`, { method: 'POST', json: body });
}
export function resetDemo(): Promise<DemoResetResponse> {
  return apiRequest('/api/v1/demo/reset', { method: 'POST', json: { confirm: 'RESET_DEMO_DATA' } });
}

export function useTransfers(params: TransferListParams) {
  return useQuery({
    queryKey: workflowKeys.transfers(params),
    queryFn: () => fetchTransfers(params),
    placeholderData: keepPreviousData,
  });
}
export function useTransfer(id: string) {
  return useQuery({ queryKey: workflowKeys.transfer(id), queryFn: () => fetchTransfer(id) });
}
export function useProposals(params: ProposalListParams) {
  return useQuery({
    queryKey: workflowKeys.proposals(params),
    queryFn: () => fetchProposals(params),
    placeholderData: keepPreviousData,
  });
}
export function useProposal(id: string) {
  return useQuery({ queryKey: workflowKeys.proposal(id), queryFn: () => fetchProposal(id) });
}
export function useAuditLogs(params: AuditListParams) {
  return useQuery({
    queryKey: workflowKeys.audit(params),
    queryFn: () => fetchAuditLogs(params),
    placeholderData: keepPreviousData,
  });
}

/** Each mutation invalidates every affected query family on success. */
function useInvalidatingMutation<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => invalidateAffected(queryClient),
  });
}

export function useCreateTransfer() {
  return useInvalidatingMutation(createTransfer);
}
export function useTransferAction(id: string) {
  return useInvalidatingMutation((v: { action: TransferAction; body?: ActionBody }) =>
    transferAction(id, v.action, v.body),
  );
}
export function useCreateProposal() {
  return useInvalidatingMutation(createProposal);
}
export function useProposalAction(id: string) {
  return useInvalidatingMutation((v: { action: ProcurementAction; body?: ActionBody }) =>
    proposalAction(id, v.action, v.body),
  );
}
export function useChangeBatchStatus(id: string) {
  return useInvalidatingMutation((body: BatchStatusChangeRequest) => changeBatchStatus(id, body));
}
export function useResetDemo() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: resetDemo,
    onSuccess: () => queryClient.invalidateQueries(),
  });
}
