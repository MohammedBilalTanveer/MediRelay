import type { ReactNode } from 'react';

/** Widget title + one-line purpose description + optional right-aligned action (plan §3.4). */
export function WidgetHeader({
  title,
  description,
  action,
  headingLevel = 2,
  id,
}: {
  title: string;
  description: string;
  action?: ReactNode;
  headingLevel?: 2 | 3;
  id?: string;
}) {
  const Heading = headingLevel === 2 ? 'h2' : 'h3';
  return (
    <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-1">
      <div className="min-w-0">
        <Heading id={id} className="text-[0.9375rem] leading-snug font-semibold text-ink">
          {title}
        </Heading>
        <p className="mt-0.5 text-[0.8125rem] leading-snug text-ink-muted">{description}</p>
      </div>
      {action ? <div className="shrink-0">{action}</div> : null}
    </div>
  );
}

/**
 * Dashboard widget surface. The header (and optional toolbar) stays put; with `maxBodyHeight`
 * the body scrolls internally with contained overscroll, so sticky table headers keep working.
 */
export function WidgetPanel({
  title,
  description,
  action,
  toolbar,
  footer,
  maxBodyHeight,
  children,
  className = '',
}: {
  title: string;
  description: string;
  action?: ReactNode;
  toolbar?: ReactNode;
  footer?: ReactNode;
  /** CSS length, e.g. '20rem'. Omit for natural height. */
  maxBodyHeight?: string;
  children: ReactNode;
  className?: string;
}) {
  const id = `widget-${title.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`;
  return (
    <section
      aria-labelledby={id}
      className={`flex min-w-0 flex-col rounded-[var(--radius-card)] border border-line bg-surface shadow-sm ${className}`}
    >
      <div className="space-y-3 border-b border-line px-5 py-3.5">
        <WidgetHeader id={id} title={title} description={description} action={action} />
        {toolbar}
      </div>
      <div
        className={
          maxBodyHeight
            ? 'relative min-h-0 flex-1 overflow-auto overscroll-contain focus-visible:outline-2 focus-visible:-outline-offset-2'
            : 'min-w-0 flex-1'
        }
        style={maxBodyHeight ? { maxHeight: maxBodyHeight } : undefined}
        // A scrollable body must be keyboard-reachable (WCAG 2.1.1, axe scrollable-region-focusable).
        tabIndex={maxBodyHeight ? 0 : undefined}
        role={maxBodyHeight ? 'group' : undefined}
        aria-labelledby={maxBodyHeight ? id : undefined}
      >
        {children}
      </div>
      {footer ? (
        <div className="border-t border-line px-4 py-2 text-xs text-ink-muted">{footer}</div>
      ) : null}
    </section>
  );
}
