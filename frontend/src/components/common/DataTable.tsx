import type { ReactNode } from 'react';

interface DataTableProps {
  /** Accessible table name (visually hidden caption). */
  caption: string;
  /** Long tables: cap the height so the sticky header stays visible while scrolling. */
  tall?: boolean;
  children: ReactNode;
}

/** Scrollable <table> wrapper. Children supply <thead>/<tbody>. */
export function DataTable({ caption, children, tall = false }: DataTableProps) {
  return (
    <div
      className={`relative overscroll-x-contain ${tall ? 'max-h-[32rem] overflow-auto overscroll-y-contain' : 'overflow-x-auto'}`}
    >
      <table className="w-full border-collapse text-left text-sm">
        <caption className="sr-only">{caption}</caption>
        {children}
      </table>
    </div>
  );
}

export const thClass =
  'sticky top-0 z-10 whitespace-nowrap border-b border-line bg-surface-muted px-3 py-2 text-xs font-semibold uppercase tracking-wide text-ink-muted';
export const thNumClass = `${thClass} text-right`;
export const tdClass = 'border-b border-line px-3 py-2 align-middle';
export const tdNumClass = `${tdClass} tabular text-right`;
export const linkClass = 'font-medium text-primary-ink underline-offset-2 hover:underline';
export const fieldClass =
  'max-w-full rounded-md border border-line bg-white px-2.5 py-1.5 text-sm text-ink focus-visible:outline-2';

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
