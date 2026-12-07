import type { ReactNode } from 'react';

/**
 * Plain table for use inside a scrolling `WidgetPanel` body. The panel body is the scroll
 * container, so the sticky `th` cells (thClass) stick to it; DataTable's own overflow wrapper
 * would capture them instead.
 */
export function PanelTable({ caption, children }: { caption: string; children: ReactNode }) {
  return (
    <table className="w-full border-collapse text-left text-sm">
      <caption className="sr-only">{caption}</caption>
      {children}
    </table>
  );
}

/** Table / Chart switch used in widget header actions. */
export function ViewToggle({
  view,
  onChange,
  label,
}: {
  view: 'table' | 'chart';
  onChange: (view: 'table' | 'chart') => void;
  label: string;
}) {
  const base = 'px-2.5 py-1 text-xs font-medium';
  const on = 'bg-primary text-white';
  const off = 'bg-surface-raised text-ink hover:bg-surface-muted';
  return (
    <div
      role="group"
      aria-label={`${label} view`}
      className="inline-flex overflow-hidden rounded-md border border-line"
    >
      <button
        type="button"
        aria-pressed={view === 'table'}
        onClick={() => onChange('table')}
        className={`${base} ${view === 'table' ? on : off}`}
      >
        Table
      </button>
      <button
        type="button"
        aria-pressed={view === 'chart'}
        onClick={() => onChange('chart')}
        className={`${base} border-l border-line ${view === 'chart' ? on : off}`}
      >
        Chart
      </button>
    </div>
  );
}

export const actionLinkClass =
  'inline-flex items-center rounded-md border border-line bg-surface-raised px-2.5 py-1 text-xs font-medium text-primary-ink hover:bg-surface-muted';
