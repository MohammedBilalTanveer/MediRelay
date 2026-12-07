import { formatDate } from './format';
import { BATCH_STATUSES, type BatchStatus } from '../types/api';
import { useMeta } from './api/system';

export const READONLY_REASON = 'Demo actions are disabled (read-only mode)';

/** Whether simulated actions may be used, and the visible reason when they may not. */
export function useDemoActions(): { enabled: boolean; reason: string | null } {
  const meta = useMeta();
  if (meta.isPending) return { enabled: false, reason: 'Checking demo mode…' };
  if (meta.isError) return { enabled: false, reason: 'Demo mode could not be confirmed' };
  if (!meta.data.demo_actions_enabled) return { enabled: false, reason: READONLY_REASON };
  return { enabled: true, reason: null };
}

export function formatDateTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return `${formatDate(iso.slice(0, 10))} ${iso.slice(11, 16)} UTC`;
}

/**
 * Statuses a batch may be changed to (DOMAIN_RULES I4, D-045). A recalled batch can never
 * return to available; it is treated as terminal here so it cannot be routed back indirectly.
 */
export function allowedBatchStatuses(current: BatchStatus): BatchStatus[] {
  if (current === 'recalled') return [];
  return BATCH_STATUSES.filter((status) => status !== current);
}
