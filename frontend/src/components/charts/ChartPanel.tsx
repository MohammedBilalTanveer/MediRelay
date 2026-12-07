import { useId, useState, type ReactNode } from 'react';

import { Card } from '../common/DataTable';

interface ChartPanelProps {
  title: string;
  /** Plain-language summary, also referenced via aria-describedby. */
  summary: string;
  chart: ReactNode;
  /** Accessible alternative: a real table with the same values. */
  table: ReactNode;
  /** Optional legend/caption shown under the chart (describe non-colour encodings here). */
  caption?: ReactNode;
  chartHeightClass?: string;
}

/**
 * Card with a visible heading, a described chart and a "Show as table" toggle so every
 * chart has a text alternative.
 */
export function ChartPanel({
  title,
  summary,
  chart,
  table,
  caption,
  chartHeightClass = 'h-64',
}: ChartPanelProps) {
  const [asTable, setAsTable] = useState(false);
  const id = useId();
  const summaryId = `${id}-summary`;
  const bodyId = `${id}-body`;

  return (
    <Card label={title}>
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 pt-3">
        <h2 className="text-base font-semibold">{title}</h2>
        <button
          type="button"
          aria-pressed={asTable}
          aria-controls={bodyId}
          onClick={() => setAsTable((value) => !value)}
          className="rounded-md border border-line bg-surface-raised px-2.5 py-1 text-xs font-medium text-ink hover:bg-surface-muted"
        >
          {asTable ? 'Show as chart' : 'Show as table'}
        </button>
      </div>
      <p id={summaryId} className="px-4 pt-1 text-sm text-ink-muted">
        {summary}
      </p>
      <div id={bodyId} className="p-4">
        {asTable ? (
          table
        ) : (
          <div
            role="img"
            aria-label={`${title} chart`}
            aria-describedby={summaryId}
            className={`${chartHeightClass} w-full min-w-0`}
          >
            {chart}
          </div>
        )}
        {caption && !asTable ? <div className="mt-2 text-xs text-ink-muted">{caption}</div> : null}
      </div>
    </Card>
  );
}
