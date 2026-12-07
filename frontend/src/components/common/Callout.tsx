import { Info, TriangleAlert } from 'lucide-react';
import type { ReactNode } from 'react';

import type { AnalyticsMeta } from '../../types/api';

/** Inline notice. `warning` tone also has an icon and text, never colour alone. */
export function Callout({
  tone = 'info',
  title,
  children,
}: {
  tone?: 'info' | 'warning';
  title?: string;
  children: ReactNode;
}) {
  const Icon = tone === 'warning' ? TriangleAlert : Info;
  const toneClass =
    tone === 'warning'
      ? 'border-warning/50 bg-warning/10 text-ink'
      : 'border-primary/30 bg-primary/5 text-ink';
  return (
    <div
      role="note"
      className={`flex gap-2.5 rounded-[var(--radius-card)] border p-3 text-sm ${toneClass}`}
    >
      <Icon
        aria-hidden="true"
        className={`mt-0.5 size-4 shrink-0 ${tone === 'warning' ? 'text-warning-ink' : 'text-primary-ink'}`}
      />
      <div className="min-w-0">
        {title ? <p className="font-semibold">{title}</p> : null}
        <div>{children}</div>
      </div>
    </div>
  );
}

/** Assumptions, limitations and warnings from an analytics response. */
export function MetaNotes({ meta }: { meta: AnalyticsMeta }) {
  const empty =
    meta.assumptions.length === 0 && meta.limitations.length === 0 && meta.warnings.length === 0;
  if (empty) return null;
  return (
    <section
      aria-label="Assumptions and limitations"
      className="grid gap-4 rounded-[var(--radius-card)] border border-line bg-surface p-4 text-sm md:grid-cols-3"
    >
      {meta.warnings.length > 0 ? (
        <div>
          <h2 className="mb-1 text-sm font-semibold">Warnings</h2>
          <ul className="list-disc space-y-0.5 pl-5">
            {meta.warnings.map((w) => (
              <li key={w.code}>{w.message}</li>
            ))}
          </ul>
        </div>
      ) : null}
      {meta.assumptions.length > 0 ? (
        <div>
          <h2 className="mb-1 text-sm font-semibold">Assumptions</h2>
          <ul className="list-disc space-y-0.5 pl-5">
            {meta.assumptions.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </div>
      ) : null}
      {meta.limitations.length > 0 ? (
        <div>
          <h2 className="mb-1 text-sm font-semibold">Limitations</h2>
          <ul className="list-disc space-y-0.5 pl-5">
            {meta.limitations.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  );
}
