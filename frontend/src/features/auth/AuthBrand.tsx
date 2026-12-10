import { Activity, Boxes, Building2, ShieldCheck, Truck, type LucideIcon } from 'lucide-react';

/** Brand mark and illustrated side panel for the sign-in pages (decorative). */

export function BrandMark({ compact = false }: { compact?: boolean }) {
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

export function BrandPanel() {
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
