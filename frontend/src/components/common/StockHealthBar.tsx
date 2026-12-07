import type { RiskCounts, StockoutRiskLevel } from '../../types/api';

const SEGMENTS: { level: StockoutRiskLevel; label: string; className: string }[] = [
  { level: 'critical', label: 'Critical', className: 'bg-critical' },
  { level: 'high', label: 'High', className: 'bg-warning' },
  { level: 'medium', label: 'Medium', className: 'bg-[#d6b67f]' },
  { level: 'low', label: 'Low', className: 'bg-success' },
  { level: 'unknown', label: 'Unknown', className: 'bg-[#b7c3cb]' },
];

/** Full text summary, e.g. "2 critical, 1 high, 0 medium, 9 low, 0 unknown". */
function riskCountsText(counts: RiskCounts): string {
  return SEGMENTS.map((s) => `${counts[s.level]} ${s.label.toLowerCase()}`).join(', ');
}

/**
 * Thin stacked bar of facility-medicine pairs per stockout risk level. Colour is never the only
 * signal: the bar has a text alternative and a tooltip, and callers show counts next to it.
 */
export function StockHealthBar({
  counts,
  className = '',
}: {
  counts: RiskCounts | null;
  className?: string;
}) {
  if (counts === null) {
    return <span className="text-xs text-ink-muted">Not assessed</span>;
  }
  const total = SEGMENTS.reduce((sum, s) => sum + counts[s.level], 0);
  if (total === 0) {
    return <span className="text-xs text-ink-muted">No medicines monitored</span>;
  }
  const text = riskCountsText(counts);
  return (
    <div
      role="img"
      aria-label={`Stock health: ${text}`}
      title={text}
      className={`flex h-2 w-full min-w-16 overflow-hidden rounded-full bg-surface-muted ${className}`}
    >
      {SEGMENTS.map((s) =>
        counts[s.level] > 0 ? (
          <span
            key={s.level}
            className={`${s.className} h-full border-r border-white/70 last:border-r-0`}
            style={{ width: `${(counts[s.level] / total) * 100}%` }}
          />
        ) : null,
      )}
    </div>
  );
}

/** Compact legend for StockHealthBar (shape + text, not colour alone). */
export function StockHealthLegend() {
  return (
    <ul className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-ink-muted" aria-label="Legend">
      {SEGMENTS.map((s) => (
        <li key={s.level} className="flex items-center gap-1">
          <span aria-hidden="true" className={`inline-block size-2.5 rounded-sm ${s.className}`} />
          {s.label}
        </li>
      ))}
    </ul>
  );
}
