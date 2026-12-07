import type { ReactNode } from 'react';

interface DataTableProps {
  /** Accessible table name (visually hidden caption). */
  caption: string;
  children: ReactNode;
}

/** Scrollable <table> wrapper. Children supply <thead>/<tbody>. */
export function DataTable({ caption, children }: DataTableProps) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-left text-sm">
        <caption className="sr-only">{caption}</caption>
        {children}
      </table>
    </div>
  );
}

export const thClass =
  'whitespace-nowrap border-b border-line bg-surface-muted px-3 py-2 text-xs font-semibold uppercase tracking-wide text-ink-muted';
export const thNumClass = `${thClass} text-right`;
export const tdClass = 'border-b border-line px-3 py-2 align-middle';
export const tdNumClass = `${tdClass} tabular text-right`;
export const linkClass = 'font-medium text-primary underline-offset-2 hover:underline';
export const fieldClass =
  'rounded-md border border-line bg-white px-2.5 py-1.5 text-sm text-ink focus-visible:outline-2';

export function Card({ children, label }: { children: ReactNode; label?: string }) {
  return (
    <section
      aria-label={label}
      className="rounded-[var(--radius-card)] border border-line bg-surface shadow-sm"
    >
      {children}
    </section>
  );
}
