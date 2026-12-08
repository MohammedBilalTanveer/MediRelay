import { useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { createPortal } from 'react-dom';

import { ApiError } from '../../lib/api/client';
import { reasonText } from './reasonCodes';

export const SIMULATED_NOTE = 'No real shipment, purchase or authorisation occurs.';

export const REASON_MIN = 3;
export const REASON_MAX = 500;

const FOCUSABLE =
  'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

interface FailedCheck {
  check: string;
  reason_code: string;
  detail: string;
}

function isFailedCheck(value: unknown): value is FailedCheck {
  return (
    isRecord(value) &&
    typeof value.check === 'string' &&
    typeof value.reason_code === 'string' &&
    typeof value.detail === 'string'
  );
}

/** Inline display of a failed API call: message, code and any reason codes (§1.1). */
export function ActionError({ error }: { error: unknown }) {
  if (!error) return null;
  const apiError = error instanceof ApiError ? error : null;
  const raw = apiError?.details?.reason_codes;
  const codes = Array.isArray(raw) ? raw.filter((c): c is string => typeof c === 'string') : [];
  const checks = apiError?.details?.failed_checks;
  const details = Array.isArray(checks) ? checks.filter(isFailedCheck) : [];
  return (
    <div
      role="alert"
      className="space-y-1.5 rounded-md border border-critical/40 bg-critical/5 p-3 text-sm"
    >
      <p className="font-medium text-critical-ink">
        {apiError ? apiError.message : 'The action failed. Nothing was changed.'}
        {apiError ? <span className="ml-2 text-xs font-normal">({apiError.code})</span> : null}
      </p>
      {codes.length > 0 ? (
        <ul className="list-disc pl-5">
          {codes.map((code) => (
            <li key={code}>{reasonText(code)}</li>
          ))}
        </ul>
      ) : null}
      {details.length > 0 ? (
        <ul className="list-disc pl-5 text-ink-muted">
          {details.map((c, i) => (
            <li key={`${c.check}-${i}`}>
              {c.check}: {c.detail}
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

export function SuccessMessage({ children }: { children: ReactNode }) {
  return (
    <p
      role="status"
      className="rounded-md border border-success/40 bg-success/10 p-3 text-sm font-medium text-success-ink"
    >
      {children}
    </p>
  );
}

interface ConfirmDialogProps {
  open: boolean;
  title: string;
  description?: ReactNode;
  confirmLabel: string;
  /** Called with the trimmed reason (or undefined when no reason is collected). */
  onConfirm: (reason: string | undefined) => void;
  onClose: () => void;
  pending?: boolean;
  error?: unknown;
  /** Collect a reason (3-500 chars). */
  reason?: 'required' | 'optional' | false;
  reasonLabel?: string;
  /** User must type exactly this text to enable the confirm button. */
  typedConfirmation?: string;
  /** Extra form fields; the parent owns their state. */
  children?: ReactNode;
  /** Extra condition that must hold to enable confirm (e.g. valid extra fields). */
  extraValid?: boolean;
  /** Show the "Simulated" label and note (default true). */
  simulated?: boolean;
}

function DialogBody({
  title,
  description,
  confirmLabel,
  onConfirm,
  onClose,
  pending = false,
  error,
  reason = false,
  reasonLabel = 'Reason',
  typedConfirmation,
  children,
  extraValid = true,
  simulated = true,
}: ConfirmDialogProps) {
  const dialogRef = useRef<HTMLDivElement>(null);
  const titleId = useId();
  const descId = useId();
  const [reasonValue, setReasonValue] = useState('');
  const [typed, setTyped] = useState('');
  const [touched, setTouched] = useState(false);

  // Move focus in, restore it on close.
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    const dialog = dialogRef.current;
    const first = dialog?.querySelector<HTMLElement>('textarea, input, select');
    (first ?? dialog)?.focus();
    return () => {
      if (previous && document.contains(previous)) previous.focus();
    };
  }, []);

  const trimmed = reasonValue.trim();
  const reasonInvalid =
    reason === 'required'
      ? trimmed.length < REASON_MIN || trimmed.length > REASON_MAX
      : reason === 'optional'
        ? trimmed.length > REASON_MAX
        : false;
  const typedInvalid = typedConfirmation !== undefined && typed !== typedConfirmation;
  const canConfirm = !pending && !reasonInvalid && !typedInvalid && extraValid;

  function onKeyDown(event: React.KeyboardEvent<HTMLDivElement>) {
    if (event.key === 'Escape') {
      event.stopPropagation();
      if (!pending) onClose();
      return;
    }
    if (event.key !== 'Tab') return;
    const nodes = Array.from(dialogRef.current?.querySelectorAll<HTMLElement>(FOCUSABLE) ?? []);
    if (nodes.length === 0) return;
    const firstNode = nodes[0]!;
    const lastNode = nodes[nodes.length - 1]!;
    if (event.shiftKey && document.activeElement === firstNode) {
      event.preventDefault();
      lastNode.focus();
    } else if (!event.shiftKey && document.activeElement === lastNode) {
      event.preventDefault();
      firstNode.focus();
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    setTouched(true);
    if (!canConfirm) return;
    onConfirm(reason ? (trimmed === '' ? undefined : trimmed) : undefined);
  }

  const fieldClass =
    'w-full rounded-md border border-line bg-white px-2.5 py-1.5 text-sm text-ink focus-visible:outline-2';

  return createPortal(
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-sidebar/60 p-4">
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descId}
        tabIndex={-1}
        onKeyDown={onKeyDown}
        className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-[var(--radius-card)] border border-line bg-surface p-5 shadow-lg"
      >
        <form onSubmit={submit} className="space-y-4" noValidate>
          <div>
            {simulated ? (
              <p className="text-xs font-semibold uppercase tracking-wide text-warning-ink">
                Simulated
              </p>
            ) : null}
            <h2 id={titleId} className="text-lg font-semibold text-ink">
              {title}
            </h2>
          </div>
          <div id={descId} className="space-y-2 text-sm text-ink-muted">
            {description}
            {simulated ? <p>{SIMULATED_NOTE}</p> : null}
          </div>
          {children}
          {reason ? (
            <div>
              <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
                {reasonLabel}
                {reason === 'optional' ? ' (optional)' : ''}
                <textarea
                  value={reasonValue}
                  onChange={(e) => setReasonValue(e.target.value)}
                  rows={3}
                  maxLength={REASON_MAX}
                  aria-invalid={touched && reasonInvalid}
                  aria-describedby={`${descId}-reason`}
                  className={fieldClass}
                />
              </label>
              <p
                id={`${descId}-reason`}
                className={`mt-1 text-xs ${touched && reasonInvalid ? 'text-critical-ink' : 'text-ink-muted'}`}
              >
                {reason === 'required'
                  ? `A reason of ${REASON_MIN}–${REASON_MAX} characters is required.`
                  : `Up to ${REASON_MAX} characters.`}
              </p>
            </div>
          ) : null}
          {typedConfirmation !== undefined ? (
            <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
              Type {typedConfirmation} to confirm
              <input
                value={typed}
                onChange={(e) => setTyped(e.target.value)}
                autoComplete="off"
                spellCheck={false}
                className={fieldClass}
              />
            </label>
          ) : null}
          <ActionError error={error} />
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              disabled={pending}
              className="rounded-md border border-line bg-surface px-3 py-1.5 text-sm font-medium hover:bg-surface-muted disabled:opacity-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={!canConfirm}
              className="rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-white hover:bg-sidebar-active disabled:cursor-not-allowed disabled:opacity-50"
            >
              {pending ? 'Working…' : confirmLabel}
            </button>
          </div>
        </form>
      </div>
    </div>,
    document.body,
  );
}

/** Modal dialog; its form state is created fresh each time it opens. */
export function ConfirmDialog(props: ConfirmDialogProps) {
  return props.open ? <DialogBody {...props} /> : null;
}
