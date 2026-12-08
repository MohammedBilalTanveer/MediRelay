export type StatusTone = 'success' | 'critical' | 'warning' | 'info' | 'neutral';

const toneClasses: Record<StatusTone, string> = {
  success: 'border-success/40 bg-success/10 text-success-ink',
  critical: 'border-critical/40 bg-critical/10 text-critical-ink',
  warning: 'border-warning/50 bg-warning/10 text-warning-ink',
  info: 'border-info/40 bg-info/10 text-info',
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
