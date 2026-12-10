import {
  useEffect,
  useId,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
  type RefObject,
} from 'react';
import { createPortal } from 'react-dom';

import { ApiError } from '../../lib/api/client';
import { trapTabKey } from './focusTrap';
import { reasonText } from './reasonCodes';

export const SIMULATED_NOTE = 'No real shipment, purchase or authorisation occurs.';

export const REASON_MIN = 3;
export const REASON_MAX = 500;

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

/** Reason codes and failed checks carried in an API error's details, if any. */
function errorDetails(apiError: ApiError | null): { codes: string[]; checks: FailedCheck[] } {
  const raw = apiError?.details?.reason_codes;
  const failed = apiError?.details?.failed_checks;
  return {
    codes: Array.isArray(raw) ? raw.filter((c): c is string => typeof c === 'string') : [],
    checks: Array.isArray(failed) ? failed.filter(isFailedCheck) : [],
  };
}

/** Inline display of a failed API call: message, code and any reason codes (§1.1). */
export function ActionError({ error }: { error: unknown }) {
  if (!error) return null;
  const apiError = error instanceof ApiError ? error : null;
  const { codes, checks } = errorDetails(apiError);
  return (
    <div
      role="alert"
      className="space-y-1.5 rounded-md border border-critical/40 bg-critical/5 p-3 text-sm"
    >
      <p className="font-medium text-critical-ink">
        {apiError ? (
          <>
            {apiError.message}
            <span className="ml-2 text-xs font-normal">({apiError.code})</span>
          </>
        ) : (
          'The action failed. Nothing was changed.'
        )}
      </p>
      {codes.length > 0 ? (
        <ul className="list-disc pl-5">
          {codes.map((code) => (
            <li key={code}>{reasonText(code)}</li>
          ))}
        </ul>
      ) : null}
      {checks.length > 0 ? (
        <ul className="list-disc pl-5 text-ink-muted">
          {checks.map((c, i) => (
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

type ReasonMode = NonNullable<ConfirmDialogProps['reason']>;

// Same boundary token as every other form control (>= 3:1, WCAG 1.4.11).
const dialogFieldClass =
  'w-full rounded-md border border-control-border bg-white px-2.5 py-1.5 text-sm text-ink focus-visible:outline-2';

function isReasonInvalid(mode: ReasonMode, trimmed: string): boolean {
  if (mode === 'required') return trimmed.length < REASON_MIN || trimmed.length > REASON_MAX;
  if (mode === 'optional') return trimmed.length > REASON_MAX;
  return false;
}

/** Moves focus to the first field (or the dialog) on open and restores it on close. */
function useDialogFocus(dialogRef: RefObject<HTMLDivElement | null>): void {
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    const dialog = dialogRef.current;
    const first = dialog?.querySelector<HTMLElement>('textarea, input, select');
    (first ?? dialog)?.focus();
    return () => {
      if (previous && document.contains(previous)) previous.focus();
    };
  }, [dialogRef]);
}

function ReasonField({
  mode,
  label,
  value,
  onChange,
  showInvalid,
  hintId,
}: {
  mode: 'required' | 'optional';
  label: string;
  value: string;
  onChange: (value: string) => void;
  showInvalid: boolean;
  hintId: string;
}) {
  return (
    <div>
      <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
        {label}
        {mode === 'optional' ? ' (optional)' : ''}
        <textarea
          value={value}
          onChange={(e) => onChange(e.target.value)}
          rows={3}
          maxLength={REASON_MAX}
          aria-invalid={showInvalid}
          aria-describedby={hintId}
          className={dialogFieldClass}
        />
      </label>
      <p
        id={hintId}
        className={`mt-1 text-xs ${showInvalid ? 'text-critical-ink' : 'text-ink-muted'}`}
      >
        {mode === 'required'
          ? `A reason of ${REASON_MIN}–${REASON_MAX} characters is required.`
          : `Up to ${REASON_MAX} characters.`}
      </p>
    </div>
  );
}

function TypedConfirmationField({
  expected,
  value,
  onChange,
}: {
  expected: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
      Type {expected} to confirm
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        autoComplete="off"
        spellCheck={false}
        className={dialogFieldClass}
      />
    </label>
  );
}

function DialogHeading({
  titleId,
  descId,
  title,
  description,
  simulated,
}: {
  titleId: string;
  descId: string;
  title: string;
  description: ReactNode;
  simulated: boolean;
}) {
  return (
    <>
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
    </>
  );
}

interface ConfirmFormOptions {
  reason: ReasonMode;
  typedConfirmation: string | undefined;
  pending: boolean;
  extraValid: boolean;
  onConfirm: (reason: string | undefined) => void;
}

/** Reason and typed-confirmation state plus the submit guard for one open dialog. */
function useConfirmForm({
  reason,
  typedConfirmation,
  pending,
  extraValid,
  onConfirm,
}: ConfirmFormOptions) {
  const [reasonValue, setReasonValue] = useState('');
  const [typed, setTyped] = useState('');
  const [touched, setTouched] = useState(false);
  const trimmed = reasonValue.trim();
  const reasonInvalid = isReasonInvalid(reason, trimmed);
  const typedInvalid = typedConfirmation !== undefined && typed !== typedConfirmation;
  const canConfirm = !pending && !reasonInvalid && !typedInvalid && extraValid;

  function submit(event: FormEvent) {
    event.preventDefault();
    setTouched(true);
    if (!canConfirm) return;
    onConfirm(reason && trimmed !== '' ? trimmed : undefined);
  }

  return {
    reasonValue,
    setReasonValue,
    typed,
    setTyped,
    touched,
    reasonInvalid,
    canConfirm,
    submit,
  };
}

function DialogButtons({
  confirmLabel,
  pending,
  canConfirm,
  onClose,
}: {
  confirmLabel: string;
  pending: boolean;
  canConfirm: boolean;
  onClose: () => void;
}) {
  return (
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
  );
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
  const form = useConfirmForm({ reason, typedConfirmation, pending, extraValid, onConfirm });
  useDialogFocus(dialogRef);

  function onKeyDown(event: React.KeyboardEvent<HTMLDivElement>) {
    if (event.key === 'Escape') {
      event.stopPropagation();
      if (!pending) onClose();
      return;
    }
    trapTabKey(event, dialogRef.current);
  }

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
        <form onSubmit={form.submit} className="space-y-4" noValidate>
          <DialogHeading
            titleId={titleId}
            descId={descId}
            title={title}
            description={description}
            simulated={simulated}
          />
          {children}
          {reason ? (
            <ReasonField
              mode={reason}
              label={reasonLabel}
              value={form.reasonValue}
              onChange={form.setReasonValue}
              showInvalid={form.touched && form.reasonInvalid}
              hintId={`${descId}-reason`}
            />
          ) : null}
          {typedConfirmation !== undefined ? (
            <TypedConfirmationField
              expected={typedConfirmation}
              value={form.typed}
              onChange={form.setTyped}
            />
          ) : null}
          <ActionError error={error} />
          <DialogButtons
            confirmLabel={confirmLabel}
            pending={pending}
            canConfirm={form.canConfirm}
            onClose={onClose}
          />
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
