import type { StatusTone } from '../../components/common/StatusBadge';
import type { BatchSort } from '../../types/api';

export const SORT_OPTIONS: { value: BatchSort; label: string }[] = [
  { value: 'expires_on', label: 'Expiry, soonest first' },
  { value: '-expires_on', label: 'Expiry, latest first' },
  { value: 'batch_number', label: 'Batch number' },
  { value: 'on_hand_quantity', label: 'On hand, lowest first' },
  { value: '-on_hand_quantity', label: 'On hand, highest first' },
];

export function describeExpiry(days: number): string {
  if (days < 0) return `expired ${Math.abs(days)} d ago`;
  if (days === 0) return 'expires today';
  return `in ${days} d`;
}

/** Usability as the API reports it: expiry first, then any other exclusion (recall, damage…). */
export function batchUsability(batch: { is_expired: boolean; is_usable: boolean }): {
  label: 'Expired' | 'Usable' | 'Not usable';
  tone: StatusTone;
} {
  if (batch.is_expired) return { label: 'Expired', tone: 'critical' };
  return batch.is_usable
    ? { label: 'Usable', tone: 'success' }
    : { label: 'Not usable', tone: 'warning' };
}
