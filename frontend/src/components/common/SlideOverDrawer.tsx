import { X } from 'lucide-react';
import { useEffect, useId, useRef, type KeyboardEvent, type ReactNode } from 'react';
import { createPortal } from 'react-dom';

import { trapTabKey } from './focusTrap';

/**
 * Accessible slide-over panel (plan §8.3). Overlays the page (never widens it), traps focus,
 * closes on Escape or backdrop click, and returns focus to the opener. Render it only while
 * open: `{selected ? <SlideOverDrawer …/> : null}`.
 */
export function SlideOverDrawer({
  title,
  description,
  side = 'left',
  onClose,
  footer,
  children,
}: {
  title: string;
  description?: string;
  side?: 'left' | 'right';
  onClose: () => void;
  footer?: ReactNode;
  children: ReactNode;
}) {
  const panelRef = useRef<HTMLDivElement>(null);
  const titleId = useId();
  const descId = useId();

  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    panelRef.current?.focus();
    const { overflow } = document.body.style;
    document.body.style.overflow = 'hidden';
    return () => {
      document.body.style.overflow = overflow;
      if (previous && document.contains(previous)) previous.focus();
    };
  }, []);

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === 'Escape') {
      event.stopPropagation();
      onClose();
      return;
    }
    trapTabKey(event, panelRef.current);
  }

  return createPortal(
    <div className="fixed inset-0 z-50">
      <div
        data-testid="drawer-overlay"
        aria-hidden="true"
        className="absolute inset-0 bg-sidebar/50"
        onClick={onClose}
      />
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={description ? descId : undefined}
        tabIndex={-1}
        onKeyDown={onKeyDown}
        className={`absolute inset-y-0 flex w-full max-w-md flex-col bg-surface-raised shadow-xl outline-none ${
          side === 'left' ? 'left-0 border-r' : 'right-0 border-l'
        } border-line`}
      >
        <div className="flex items-start justify-between gap-3 border-b border-line px-5 py-4">
          <div className="min-w-0">
            <h2 id={titleId} className="break-words text-base font-semibold text-ink">
              {title}
            </h2>
            {description ? (
              <p id={descId} className="mt-0.5 text-sm text-ink-muted">
                {description}
              </p>
            ) : null}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close details"
            className="rounded-md p-1.5 text-ink-muted hover:bg-surface-muted hover:text-ink"
          >
            <X aria-hidden="true" className="size-5" />
          </button>
        </div>
        {/* Focusable so keyboard users can scroll long content (axe scrollable-region-focusable). */}
        <div
          tabIndex={0}
          role="region"
          aria-labelledby={titleId}
          className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-5 py-4 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-primary"
        >
          {children}
        </div>
        {footer ? <div className="border-t border-line px-5 py-3">{footer}</div> : null}
      </div>
    </div>,
    document.body,
  );
}
