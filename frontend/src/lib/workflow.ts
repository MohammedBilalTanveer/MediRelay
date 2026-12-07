import { formatDate } from './format';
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
