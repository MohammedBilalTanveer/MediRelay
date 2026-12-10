import type {
  ProcurementAction,
  ProcurementStatus,
  TransferAction,
  TransferStatus,
} from '../types/api';

/** Valid transfer transitions per status (DOMAIN_RULES T1). */
export const TRANSFER_TRANSITIONS: Record<TransferStatus, TransferAction[]> = {
  draft: [],
  proposed: ['approve', 'reject', 'cancel'],
  approved: ['dispatch-simulated', 'cancel'],
  rejected: [],
  cancelled: [],
  dispatched_simulated: ['receive-simulated'],
  received_simulated: [],
};

/** Valid transitions per status (DOMAIN_RULES PW1). */
export const PROCUREMENT_TRANSITIONS: Record<ProcurementStatus, ProcurementAction[]> = {
  proposed: ['approve', 'reject', 'cancel'],
  approved: ['order-simulated', 'cancel'],
  rejected: [],
  cancelled: [],
  ordered_simulated: ['receive-simulated'],
  received_simulated: [],
};

/**
 * Request body for a decision action. Approval takes an optional comment; rejection and
 * cancellation require a reason; other transitions send an empty body.
 */
export function decisionBody(
  action: TransferAction | ProcurementAction,
  reason: string | undefined,
): { comment?: string; reason?: string } {
  if (action === 'approve') return reason ? { comment: reason } : {};
  if (action === 'reject' || action === 'cancel') return { reason };
  return {};
}
