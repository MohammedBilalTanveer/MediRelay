/** Placeholder block shown while data loads. Purely decorative (aria-hidden). */
export function Skeleton({ className = '' }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={`animate-pulse rounded bg-surface-muted motion-reduce:animate-none ${className}`}
    />
  );
}

/**
 * Loading placeholder with an accessible `role="status"` label. `variant` picks a rough
 * layout: KPI row + table ("page"), table only ("table") or a single panel ("panel").
 */
export function SkeletonLoader({
  label = 'Loading…',
  variant = 'page',
}: {
  label?: string;
  variant?: 'page' | 'table' | 'panel';
}) {
  return (
    <div role="status" aria-live="polite" className="space-y-4">
      <span className="sr-only">{label}</span>
      {variant === 'page' ? (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {Array.from({ length: 4 }, (_, i) => (
            <Skeleton key={i} className="h-16" />
          ))}
        </div>
      ) : null}
      {variant === 'panel' ? <Skeleton className="h-40" /> : null}
      {variant !== 'panel' ? (
        <div className="space-y-2 rounded-[var(--radius-card)] border border-line bg-surface p-4">
          <Skeleton className="h-4 w-40" />
          {Array.from({ length: 5 }, (_, i) => (
            <Skeleton key={i} className="h-7" />
          ))}
        </div>
      ) : null}
    </div>
  );
}
