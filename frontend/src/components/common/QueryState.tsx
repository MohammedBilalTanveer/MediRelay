import type { UseQueryResult } from '@tanstack/react-query';
import type { ReactNode } from 'react';

import { ApiError } from '../../lib/api/client';
import { errorMessage } from './labels';
import { SkeletonLoader } from './Skeleton';

export function LoadingState({
  label = 'Loading…',
  variant = 'table',
}: {
  label?: string;
  variant?: 'page' | 'table' | 'panel';
}) {
  return (
    <div className="py-2">
      <SkeletonLoader label={label} variant={variant} />
    </div>
  );
}

interface ErrorStateProps {
  error: unknown;
  onRetry: () => void;
  /** Overrides the headline for specific API errors; the API message is still shown. */
  messageFor?: (error: ApiError) => string | undefined;
}

export function ErrorState({ error, onRetry, messageFor }: ErrorStateProps) {
  const custom = error instanceof ApiError ? messageFor?.(error) : undefined;
  return (
    <div
      role="alert"
      className="space-y-3 rounded-[var(--radius-card)] border border-critical/40 bg-critical/5 p-5"
    >
      <p className="text-sm font-medium text-critical-ink">{custom ?? errorMessage(error)}</p>
      {custom ? <p className="text-sm text-ink-muted">{errorMessage(error)}</p> : null}
      <button
        type="button"
        onClick={onRetry}
        className="rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-white hover:bg-sidebar-active"
      >
        Retry
      </button>
    </div>
  );
}

export function EmptyState({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="px-4 py-10 text-center">
      <p className="text-sm font-medium text-ink">{title}</p>
      {hint ? <p className="mt-1 text-sm text-ink-muted">{hint}</p> : null}
    </div>
  );
}

/** Subtle inline indicator shown while a background refetch is in flight. */
export function UpdatingIndicator({ active }: { active: boolean }) {
  return (
    <span role="status" aria-live="polite" className="text-xs text-ink-muted">
      {active ? 'Updating…' : ''}
    </span>
  );
}

interface QueryContentProps<T> {
  query: UseQueryResult<T>;
  loadingLabel: string;
  loadingVariant?: 'page' | 'table' | 'panel';
  /** Pads the error panel when the content sits flush inside a table card. */
  insetError?: boolean;
  /** When it returns true, `empty` is shown instead of the content. */
  isEmpty?: (data: T) => boolean;
  empty?: ReactNode;
  children: (data: T) => ReactNode;
}

/**
 * The one loading → error → empty → content sequence for a query-backed region, so every page
 * shows the same accessible states and retries the same way.
 */
export function QueryContent<T>({
  query,
  loadingLabel,
  loadingVariant,
  insetError = false,
  isEmpty,
  empty,
  children,
}: QueryContentProps<T>) {
  if (query.isPending) return <LoadingState label={loadingLabel} variant={loadingVariant} />;
  if (query.isError) {
    const error = <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
    return insetError ? <div className="p-4">{error}</div> : error;
  }
  if (isEmpty?.(query.data)) return <>{empty}</>;
  return <>{children(query.data)}</>;
}
