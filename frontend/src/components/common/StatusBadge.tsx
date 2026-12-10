import type { ReactNode } from 'react';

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

// Shape differs per tone so status is never conveyed by colour alone (WCAG 1.4.1). Shapes are
// drawn as SVG rather than text glyphs, so they carry no text for contrast tools to misread.
const toneShape: Record<StatusTone, ReactNode> = {
  success: <circle cx="5" cy="5" r="4" fill="currentColor" />,
  critical: <rect x="1" y="1" width="8" height="8" fill="currentColor" />,
  warning: <path d="M5 0.8 9.4 9H0.6Z" fill="currentColor" />,
  info: <path d="M5 0.5 9.5 5 5 9.5 0.5 5Z" fill="currentColor" />,
  neutral: <circle cx="5" cy="5" r="3.6" fill="none" stroke="currentColor" strokeWidth="1.5" />,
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
      <svg
        aria-hidden="true"
        focusable="false"
        viewBox="0 0 10 10"
        className="size-2.5 shrink-0"
        data-shape={tone}
      >
        {toneShape[tone]}
      </svg>
      {label}
    </span>
  );
}
