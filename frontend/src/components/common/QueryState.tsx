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
