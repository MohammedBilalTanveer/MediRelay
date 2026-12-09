import {
  useState,
  type ChangeEventHandler,
  type FocusEventHandler,
  type InputHTMLAttributes,
  type ReactNode,
} from 'react';
import {
  Activity,
  ArrowRight,
  Boxes,
  Building2,
  CheckCircle2,
  Eye,
  EyeOff,
  LockKeyhole,
  ShieldCheck,
  Truck,
  type LucideIcon,
} from 'lucide-react';

function BrandMark({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-3">
      <span
        aria-hidden="true"
        className={`grid place-items-center rounded-xl bg-primary text-white shadow-sm ${compact ? 'size-10' : 'size-11'}`}
      >
        <ShieldCheck size={compact ? 21 : 23} strokeWidth={1.8} />
      </span>
      <span className="leading-tight">
        <span className="block text-[0.95rem] font-semibold tracking-[0.01em]">MediRelay</span>
        <span className="mt-0.5 block text-[0.68rem] font-medium tracking-[0.18em] text-ink-muted uppercase">
          Sentinel
        </span>
      </span>
    </div>
  );
}

function NetworkIllustration() {
  return (
    <div
      aria-hidden="true"
      className="relative mt-8 min-h-56 overflow-hidden rounded-2xl border border-white/10 bg-white/[0.045] p-5"
    >
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_55%_45%,rgba(87,160,169,0.16),transparent_64%)]" />
      <div className="relative flex items-center justify-between text-[0.64rem] font-semibold tracking-[0.16em] text-slate-300 uppercase">
        <span>Supply network</span>
        <span className="flex items-center gap-2 text-[#a9d8d1]">
          <span className="size-1.5 rounded-full bg-[#81bdb2]" />
          Connected
        </span>
      </div>
      <div className="relative mt-5 h-36">
        <svg
          className="absolute inset-0 size-full"
          viewBox="0 0 420 150"
          fill="none"
          preserveAspectRatio="xMidYMid meet"
        >
          <path
            d="M75 77L178 42L270 75L353 37M75 77L168 121L270 75L353 113"
            stroke="#76AEB4"
            strokeOpacity=".52"
            strokeWidth="1.5"
            strokeDasharray="4 6"
          />
          <path
            d="M178 42L168 121M270 75L353 37M270 75L353 113"
            stroke="#76AEB4"
            strokeOpacity=".24"
          />
          <circle cx="75" cy="77" r="13" fill="#397B96" fillOpacity=".3" stroke="#85B9BF" />
          <circle cx="178" cy="42" r="10" fill="#548C88" fillOpacity=".4" stroke="#9BCBC2" />
          <circle cx="168" cy="121" r="8" fill="#397B96" fillOpacity=".36" stroke="#85B9BF" />
          <circle cx="270" cy="75" r="17" fill="#548C88" fillOpacity=".24" stroke="#9BCBC2" />
          <circle cx="353" cy="37" r="9" fill="#397B96" fillOpacity=".4" stroke="#85B9BF" />
          <circle cx="353" cy="113" r="11" fill="#548C88" fillOpacity=".36" stroke="#9BCBC2" />
        </svg>
        <div className="absolute left-[12%] top-[39%] grid size-8 place-items-center rounded-lg border border-white/15 bg-[#203e50] text-[#c8e2e4] shadow-md">
          <Building2 size={15} />
        </div>
        <div className="absolute left-[60%] top-[40%] grid size-9 place-items-center rounded-xl border border-white/15 bg-[#244d5b] text-[#c8e2e4] shadow-md">
          <Boxes size={17} />
        </div>
        <div className="absolute right-[10%] top-[12%] grid size-7 place-items-center rounded-lg border border-white/15 bg-[#203e50] text-[#c8e2e4] shadow-md">
          <Truck size={14} />
        </div>
        <div className="absolute right-[10%] bottom-[5%] grid size-7 place-items-center rounded-lg border border-white/15 bg-[#203e50] text-[#c8e2e4] shadow-md">
          <Building2 size={14} />
        </div>
      </div>
      <div className="relative flex items-center gap-2 border-t border-white/10 pt-3 text-xs text-slate-300">
        <Activity size={14} className="text-[#9bcfc4]" />
        Better visibility across every handoff
      </div>
    </div>
  );
}

const highlights: { icon: LucideIcon; title: string; description: string }[] = [
  {
    icon: Boxes,
    title: 'Inventory intelligence',
    description: 'A clearer picture of supply across facilities.',
  },
  {
    icon: Activity,
    title: 'Earlier shortage signals',
    description: 'Spot emerging risk before it becomes urgent.',
  },
  {
    icon: Truck,
    title: 'Controlled redistribution',
    description: 'Evaluate safe, explainable options between sites.',
  },
];

function BrandPanel() {
  return (
    <aside
      aria-label="About MediRelay Sentinel"
      className="relative hidden flex-col justify-between overflow-hidden bg-sidebar px-9 py-9 text-white md:flex lg:px-12 lg:py-11"
      style={{
        backgroundImage:
          'radial-gradient(ellipse at 20% 5%, rgba(84,140,136,0.2), transparent 45%), linear-gradient(145deg, #1d394a 0%, #172b3a 58%, #142735 100%)',
      }}
    >
      <div className="pointer-events-none absolute -right-32 -top-24 size-80 rounded-full border border-white/[0.045]" />
      <div className="pointer-events-none absolute -right-20 -top-12 size-56 rounded-full border border-white/[0.05]" />
      <div className="relative">
        <BrandMark />
      </div>

      <div className="relative mt-12">
        <p className="text-[0.68rem] font-semibold tracking-[0.2em] text-[#a9d8d1] uppercase">
          Healthcare supply intelligence
        </p>
        <h2 className="mt-4 max-w-lg text-[2rem] leading-[1.16] font-semibold tracking-[-0.035em] text-white lg:text-[2.45rem]">
          Smarter medicine supply.
          <span className="mt-1 block text-slate-200">Stronger continuity of care.</span>
        </h2>
        <p className="mt-4 max-w-md text-sm leading-6 text-slate-300">
          Bring inventory signals, shortage forecasts and redistribution decisions into one
          dependable operational view.
        </p>

        <ul className="mt-7 space-y-4">
          {highlights.map(({ icon: Icon, title, description }) => (
            <li key={title} className="flex items-start gap-3">
              <span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-lg border border-white/10 bg-white/[0.06] text-[#b8dcd5]">
                <Icon size={16} strokeWidth={1.8} />
              </span>
              <span>
                <span className="block text-sm font-medium text-slate-100">{title}</span>
                <span className="mt-0.5 block text-xs leading-5 text-slate-400">{description}</span>
              </span>
            </li>
          ))}
        </ul>

        <NetworkIllustration />
      </div>

      <p className="relative mt-8 text-[0.65rem] font-medium tracking-[0.16em] text-slate-400 uppercase">
        Clear signals. More resilient supply.
      </p>
    </aside>
  );
}

export function AuthLayout({
  title,
  description,
  eyebrow = 'Secure workspace access',
  children,
}: {
  title: string;
  description: string;
  eyebrow?: string;
  children: ReactNode;
}) {
  return (
    <main className="relative min-h-screen overflow-hidden bg-canvas sm:px-5 sm:py-6 lg:px-8">
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
        <div className="absolute -right-36 -top-40 size-[30rem] rounded-full bg-[#dce9ed]/70 blur-3xl" />
        <div className="absolute -bottom-48 -left-36 size-[28rem] rounded-full bg-[#e1ecea]/70 blur-3xl" />
      </div>
      <div className="relative mx-auto grid min-h-screen w-full max-w-[1320px] overflow-hidden bg-surface shadow-none sm:min-h-[calc(100vh-3rem)] sm:rounded-2xl sm:shadow-[0_24px_70px_-38px_rgba(23,43,58,0.35)] md:grid-cols-[minmax(0,0.95fr)_minmax(440px,1.05fr)] md:rounded-[1.65rem] md:border md:border-white/80">
        <BrandPanel />
        <section
          aria-labelledby="auth-page-title"
          className="flex min-w-0 items-center justify-center px-5 py-8 sm:px-8 sm:py-10 md:px-10 lg:px-14 lg:py-12"
        >
          <div className="w-full max-w-[430px]">
            <div className="mb-8 md:hidden">
              <BrandMark compact />
            </div>
            <div className="mb-7">
              <p className="text-[0.67rem] font-semibold tracking-[0.17em] text-secondary-ink uppercase">
                {eyebrow}
              </p>
              <h1
                id="auth-page-title"
                className="mt-2.5 text-[1.9rem] leading-tight font-semibold tracking-[-0.035em] text-ink sm:text-[2.1rem]"
              >
                {title}
              </h1>
              <p className="mt-2 max-w-md text-sm leading-6 text-ink-muted">{description}</p>
            </div>
            {children}
            <p className="mt-8 text-center text-xs leading-5 text-ink-muted">
              MediRelay Sentinel <span aria-hidden="true">·</span> Supply continuity, made clearer
            </p>
          </div>
        </section>
      </div>
    </main>
  );
}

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
            : 'border-line-strong hover:border-[#adbdc7] focus-within:border-primary focus-within:ring-primary/10'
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
