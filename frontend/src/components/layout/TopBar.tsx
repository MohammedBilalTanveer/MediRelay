import { CalendarDays, Info, Menu } from 'lucide-react';

import { useMeta } from '../../lib/api/system';
import { formatDate } from '../../lib/format';
import { AccountMenu } from './AccountMenu';
import { ResetDemoControl } from './ResetDemoControl';

/** Header with business date, account controls and the persistent data-mode label. */
export function TopBar({
  drawerOpen,
  onOpenDrawer,
}: {
  drawerOpen: boolean;
  onOpenDrawer: () => void;
}) {
  const meta = useMeta();
  const liveData = meta.data?.app_data_mode === 'live';
  return (
    <>
      <header className="flex min-h-14 flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-line bg-surface px-4 py-2 shadow-[0_1px_0_rgb(23_43_58/0.03)] md:px-6">
        <div className="flex min-w-0 items-center gap-3">
          <button
            type="button"
            className="rounded-md border border-line bg-surface-raised p-1.5 text-ink md:hidden"
            aria-label="Open navigation"
            aria-expanded={drawerOpen}
            aria-controls="app-sidebar"
            onClick={onOpenDrawer}
          >
            <Menu aria-hidden="true" className="size-5" />
          </button>
          {/* Utility context only: the page's own <h1> is the single visible title. */}
          <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1 text-sm">
            <span className="font-semibold text-ink">Regional Supply Operations</span>
            <span aria-hidden="true" className="hidden h-4 w-px bg-line-strong sm:block" />
            <span className="inline-flex items-center gap-1.5 text-ink-muted">
              <CalendarDays aria-hidden="true" className="size-4 text-muted" />
              Business date
              <span className="tabular font-semibold text-ink">
                {meta.data ? formatDate(meta.data.business_date) : '—'}
              </span>
              {meta.data?.business_date_fixed ? (
                <span className="rounded border border-line bg-surface-muted px-1.5 py-px text-xs">
                  fixed for demo
                </span>
              ) : null}
            </span>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <ResetDemoControl />
          <AccountMenu />
          <span
            role="status"
            className="rounded-md border border-warning/50 bg-warning/10 px-2.5 py-1 text-xs font-semibold tracking-wide text-warning-ink"
          >
            {liveData ? 'LIVE MODE · AUTHENTICATED DATA' : 'DEMO MODE · SYNTHETIC DATA'}
          </span>
        </div>
      </header>
      <div className="flex items-center gap-2 border-b border-line bg-surface-subtle px-4 py-1.5 text-xs text-ink-muted md:px-6">
        <Info aria-hidden="true" className="size-3.5 shrink-0" />
        <p>
          {liveData
            ? 'Authenticated live-data mode — prototype decision support only'
            : 'Synthetic demo environment — no real hospital data or shipments'}
        </p>
      </div>
    </>
  );
}
