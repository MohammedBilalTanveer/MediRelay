export type StatusTone = 'success' | 'critical' | 'warning' | 'info' | 'neutral';

// Opaque tints (10% of the tone over the surface colour), not translucent ones: a badge then has
// the same contrast on the grey canvas as on a white card (WCAG 1.4.3, checked in contrast.test.ts).
const toneClasses: Record<StatusTone, string> = {
  success:
    'border-success/40 bg-[color-mix(in_srgb,var(--color-success)_10%,var(--color-surface))] text-success-ink',
  critical:
    'border-critical/40 bg-[color-mix(in_srgb,var(--color-critical)_10%,var(--color-surface))] text-critical-ink',
  warning:
    'border-warning/50 bg-[color-mix(in_srgb,var(--color-warning)_10%,var(--color-surface))] text-warning-ink',
  info: 'border-info/40 bg-[color-mix(in_srgb,var(--color-info)_10%,var(--color-surface))] text-info',
  neutral: 'border-line bg-surface-muted text-ink-muted',
};

// Shape differs per tone so status is never conveyed by colour alone (WCAG 1.4.1).
const toneSymbol: Record<StatusTone, string> = {
  success: '●',
  critical: '■',
  warning: '▲',
  info: '◆',
  neutral: '○',
};

interface StatusBadgeProps {
  tone: StatusTone;
  label: string;
}

export function StatusBadge({ tone, label }: StatusBadgeProps) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-md border px-2 py-0.5 text-[0.8125rem] leading-5 font-medium ${toneClasses[tone]}`}
    >
      <span aria-hidden="true" className="text-xs leading-none">
        {toneSymbol[tone]}
      </span>
      {label}
    </span>
  );
}
