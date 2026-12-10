import {
  useState,
  type ChangeEventHandler,
  type FocusEventHandler,
  type InputHTMLAttributes,
  type ReactNode,
} from 'react';
import {
  ArrowRight,
  CheckCircle2,
  Eye,
  EyeOff,
  LockKeyhole,
  ShieldCheck,
  type LucideIcon,
} from 'lucide-react';

/** Form controls shared by sign-in, signup and password-change pages. */

interface AuthFieldFrameProps {
  id: string;
  label: string;
  icon: LucideIcon;
  hint?: ReactNode;
  error?: string;
  children: ReactNode;
}

function AuthFieldFrame({ id, label, icon: Icon, hint, error, children }: AuthFieldFrameProps) {
  const hintId = `${id}-hint`;
  const errorId = `${id}-error`;

  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block text-sm font-medium text-ink">
        {label}
      </label>
      <div
        className={`group flex min-h-12 items-center rounded-xl border bg-white shadow-[inset_0_1px_1px_rgba(23,43,58,0.025)] transition-[border-color,box-shadow] focus-within:ring-4 ${
          error
            ? 'border-critical focus-within:border-critical focus-within:ring-critical/10'
            : 'border-control-border hover:border-ink-muted focus-within:border-primary focus-within:ring-primary/10'
        }`}
      >
        <Icon
          aria-hidden="true"
          size={17}
          className={`ml-3.5 shrink-0 ${error ? 'text-critical-ink' : 'text-ink-muted'}`}
        />
        {children}
      </div>
      {hint ? (
        <p id={hintId} className="text-xs leading-5 text-ink-muted">
          {hint}
        </p>
      ) : null}
      {error ? (
        <p id={errorId} className="flex items-start gap-1.5 text-xs leading-5 text-critical-ink">
          <span aria-hidden="true" className="mt-0.5 font-bold">
            !
          </span>
          {error}
        </p>
      ) : null}
    </div>
  );
}

type AuthTextFieldProps = Omit<
  InputHTMLAttributes<HTMLInputElement>,
  'className' | 'id' | 'type'
> & {
  id: string;
  label: string;
  type?: 'text' | 'email';
  icon?: LucideIcon;
  hint?: ReactNode;
  error?: string;
};

const inputClass =
  'min-w-0 flex-1 bg-transparent px-3.5 py-3 text-sm text-ink outline-none placeholder:text-muted disabled:cursor-not-allowed disabled:opacity-60';

export function AuthTextField({
  id,
  label,
  type = 'text',
  icon = LockKeyhole,
  hint,
  error,
  ...inputProps
}: AuthTextFieldProps) {
  return (
    <AuthFieldFrame id={id} label={label} icon={icon} hint={hint} error={error}>
      <input
        id={id}
        type={type}
        className={inputClass}
        aria-invalid={Boolean(error)}
        aria-describedby={[hint ? `${id}-hint` : null, error ? `${id}-error` : null]
          .filter(Boolean)
          .join(' ')}
        {...inputProps}
      />
    </AuthFieldFrame>
  );
}

export function PasswordField({
  id,
  label,
  value,
  onChange,
  autoComplete,
  hint,
  error,
  required = true,
  minLength,
  maxLength,
  onBlur,
}: {
  id: string;
  label: string;
  value: string;
  onChange: ChangeEventHandler<HTMLInputElement>;
  autoComplete: string;
  hint?: ReactNode;
  error?: string;
  required?: boolean;
  minLength?: number;
  maxLength?: number;
  onBlur?: FocusEventHandler<HTMLInputElement>;
}) {
  const [visible, setVisible] = useState(false);

  return (
    <AuthFieldFrame id={id} label={label} icon={LockKeyhole} hint={hint} error={error}>
      <input
        id={id}
        type={visible ? 'text' : 'password'}
        value={value}
        onChange={onChange}
        onBlur={onBlur}
        autoComplete={autoComplete}
        required={required}
        minLength={minLength}
        maxLength={maxLength}
        aria-invalid={Boolean(error)}
        aria-describedby={[hint ? `${id}-hint` : null, error ? `${id}-error` : null]
          .filter(Boolean)
          .join(' ')}
        className={`${inputClass} pr-1`}
      />
      <button
        type="button"
        aria-label={visible ? `Hide ${label.toLowerCase()}` : `Show ${label.toLowerCase()}`}
        aria-pressed={visible}
        onClick={() => setVisible((current) => !current)}
        className="mr-2 grid size-9 shrink-0 place-items-center rounded-lg text-ink-muted transition-colors hover:bg-surface-muted hover:text-ink focus-visible:outline-primary"
      >
        {visible ? <EyeOff size={17} /> : <Eye size={17} />}
      </button>
    </AuthFieldFrame>
  );
}

export function AuthSubmitButton({
  pending,
  children,
  pendingLabel,
}: {
  pending: boolean;
  children: ReactNode;
  pendingLabel: string;
}) {
  return (
    <button
      type="submit"
      disabled={pending}
      aria-busy={pending}
      className="group flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-sidebar px-5 py-3 text-sm font-semibold text-white shadow-[0_5px_14px_-7px_rgba(23,43,58,0.65)] transition-[background-color,box-shadow,transform] hover:bg-[#23465a] hover:shadow-[0_8px_18px_-8px_rgba(23,43,58,0.72)] active:translate-y-px disabled:cursor-wait disabled:opacity-70 focus-visible:outline-primary"
    >
      {pending ? (
        <span
          aria-hidden="true"
          className="size-4 animate-spin rounded-full border-2 border-white/35 border-t-white motion-reduce:animate-none"
        />
      ) : null}
      <span>{pending ? pendingLabel : children}</span>
      {!pending ? (
        <ArrowRight
          aria-hidden="true"
          size={16}
          className="transition-transform group-hover:translate-x-0.5 motion-reduce:transition-none"
        />
      ) : null}
    </button>
  );
}

export function AuthErrorMessage({ children }: { children: ReactNode }) {
  return (
    <div
      role="alert"
      aria-live="assertive"
      className="flex items-start gap-2.5 rounded-xl border border-critical/25 bg-[#fbf3f2] px-3.5 py-3 text-sm leading-5 text-critical-ink"
    >
      <span
        aria-hidden="true"
        className="mt-0.5 grid size-4 shrink-0 place-items-center rounded-full border border-current text-[0.62rem] font-bold"
      >
        !
      </span>
      <p>{children}</p>
    </div>
  );
}

export function AuthInfoMessage({
  children,
  tone = 'info',
}: {
  children: ReactNode;
  tone?: 'info' | 'success';
}) {
  const Icon = tone === 'success' ? CheckCircle2 : ShieldCheck;

  return (
    <div
      role="status"
      className={`flex items-start gap-2.5 rounded-xl border px-3.5 py-3 text-xs leading-5 ${
        tone === 'success'
          ? 'border-success/20 bg-[#f2f7f3] text-success-ink'
          : 'border-[#dce8ed] bg-[#f4f8fa] text-ink-muted'
      }`}
    >
      <Icon aria-hidden="true" size={16} className="mt-0.5 shrink-0" />
      <div>{children}</div>
    </div>
  );
}
