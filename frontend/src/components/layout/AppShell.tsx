import { CalendarDays, Info, Menu, PanelLeftClose, PanelLeftOpen, X } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigation } from 'react-router';

import { useAuth } from '../../app/useAuth';
import { useMeta } from '../../lib/api/system';
import { formatDate } from '../../lib/format';
import { AccountMenu } from './AccountMenu';
import { useEscapeKey } from './useEscapeKey';
import { ResetDemoControl } from './ResetDemoControl';
import { useDashboardSummary } from '../../lib/api/analytics';
import { activeNavItem, UTILITY_NAV_ITEM, visibleNavigation, type NavItem } from './navItems';

export const SIDEBAR_STORAGE_KEY = 'medirelay.sidebar.collapsed';

function readCollapsed(): boolean {
  try {
    return window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === 'true';
  } catch {
    return false;
  }
}

function SidebarLink({
  item,
  active,
  collapsed,
  count,
  onNavigate,
}: {
  item: NavItem;
  active: boolean;
  collapsed: boolean;
  count?: number;
  onNavigate: () => void;
}) {
  const Icon = item.icon;
  const showCount = count !== undefined && count > 0;
  return (
    <NavLink
      to={item.to}
      title={collapsed ? (showCount ? `${item.label} (${count} pending)` : item.label) : undefined}
      aria-current={active ? 'page' : undefined}
      onClick={onNavigate}
      className={`focus-on-dark relative flex items-center gap-3 rounded-md px-3 py-1.5 text-sm transition-colors ${
        collapsed ? 'md:justify-center md:px-0' : ''
      } ${
        active
          ? 'bg-sidebar-active font-semibold text-white before:absolute before:inset-y-1.5 before:left-0 before:w-[3px] before:rounded-full before:bg-[#8cc3d6]'
          : 'text-white/80 hover:bg-sidebar-hover hover:text-white'
      }`}
    >
      <span className="relative shrink-0">
        <Icon aria-hidden="true" className="size-4.5" />
        {showCount && collapsed ? (
          <span
            aria-hidden="true"
            className="absolute -top-1 -right-1.5 hidden size-2 rounded-full bg-warning md:block"
          />
        ) : null}
      </span>
      <span className={`min-w-0 flex-1 truncate ${collapsed ? 'md:sr-only' : ''}`}>
        {item.label}
        {/* Name comes from content (no aria-label), so it always contains the visible text. */}
        {showCount ? <span className="sr-only">, {count} pending</span> : null}
      </span>
      {showCount ? (
        <span
          aria-hidden="true"
          className={`tabular rounded-full bg-white/15 px-1.5 py-px text-[0.7rem] font-semibold text-white ${
            collapsed ? 'md:sr-only' : ''
          }`}
        >
          {count}
        </span>
      ) : null}
    </NavLink>
  );
}

export function AppShell() {
  const { auth } = useAuth();
  const meta = useMeta();
  const liveData = meta.data?.app_data_mode === 'live';
  const summary = useDashboardSummary();
  const location = useLocation();
  const pageLoading = useNavigation().state === 'loading';
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const closeDrawer = useCallback(() => setDrawerOpen(false), []);
  useEscapeKey(drawerOpen, closeDrawer);

  useEffect(() => {
    try {
      window.localStorage.setItem(SIDEBAR_STORAGE_KEY, String(collapsed));
    } catch {
      /* storage unavailable: preference simply is not persisted */
    }
  }, [collapsed]);

  const {
    groups: visibleGroups,
    showUtility,
    linkable,
  } = visibleNavigation(auth?.user.permissions ?? []);
  const active = activeNavItem(linkable, location.pathname);
  const pendingApprovals = summary.data?.kpis?.pending_approvals;
  const pageTitle = active?.label ?? 'MediRelay Sentinel';
  useEffect(() => {
    document.title =
      pageTitle === 'MediRelay Sentinel' ? pageTitle : `${pageTitle} · MediRelay Sentinel`;
  }, [pageTitle]);
  const labelHidden = collapsed ? 'md:sr-only' : '';

  return (
    <div className="min-h-screen bg-canvas md:flex">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded focus:bg-surface focus:px-3 focus:py-2"
      >
        Skip to content
      </a>

      {drawerOpen ? (
        <div
          data-testid="drawer-backdrop"
          className="fixed inset-0 z-30 bg-ink/50 md:hidden"
          onClick={closeDrawer}
        />
      ) : null}

      <aside
        id="app-sidebar"
        data-collapsed={collapsed}
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col bg-sidebar text-white transition-transform md:sticky md:top-0 md:z-auto md:h-screen md:shrink-0 md:translate-x-0 ${
          drawerOpen ? 'translate-x-0' : '-translate-x-full'
        } ${collapsed ? 'md:w-16' : 'md:w-60'}`}
      >
        <div className="flex items-center justify-between gap-2 px-4 py-4">
          <div className={labelHidden}>
            <p className="text-sm font-semibold tracking-wide">MediRelay Sentinel</p>
            <p className="text-xs text-white/75">Supply decision support</p>
          </div>
          <button
            type="button"
            className="focus-on-dark rounded p-1.5 text-white/85 hover:bg-white/10 md:hidden"
            aria-label="Close navigation"
            onClick={closeDrawer}
          >
            <X aria-hidden="true" className="size-5" />
          </button>
        </div>

        <nav
          id="primary-nav"
          aria-label="Primary"
          className="sidebar-scroll flex-1 overflow-y-auto overscroll-contain px-2 pb-3"
        >
          {visibleGroups.map((group, index) => (
            <div key={group.label} className={index === 0 ? '' : 'mt-3'}>
              {collapsed ? (
                index === 0 ? null : (
                  <div
                    aria-hidden="true"
                    className="mx-3 mb-2 hidden border-t border-white/10 md:block"
                  />
                )
              ) : null}
              <h2
                id={`nav-group-${group.label}`}
                className={`mb-1 px-3 text-[0.68rem] font-semibold tracking-[0.08em] text-sidebar-heading uppercase ${labelHidden}`}
              >
                {group.label}
              </h2>
              <ul aria-labelledby={`nav-group-${group.label}`} className="space-y-0.5">
                {group.items.map((item) => (
                  <li key={item.to}>
                    <SidebarLink
                      item={item}
                      active={active?.to === item.to}
                      collapsed={collapsed}
                      count={item.badge === 'pendingApprovals' ? pendingApprovals : undefined}
                      onNavigate={closeDrawer}
                    />
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>

        <div className="border-t border-white/10 px-2 pt-2">
          {showUtility ? (
            <SidebarLink
              item={UTILITY_NAV_ITEM}
              active={active?.to === UTILITY_NAV_ITEM.to}
              collapsed={collapsed}
              onNavigate={closeDrawer}
            />
          ) : null}
        </div>

        <div className="hidden p-2 md:block">
          <button
            type="button"
            className={`focus-on-dark flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm text-white/85 hover:bg-white/10 ${
              collapsed ? 'justify-center px-0' : ''
            }`}
            aria-expanded={!collapsed}
            aria-controls="primary-nav"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            onClick={() => setCollapsed((value) => !value)}
          >
            {collapsed ? (
              <PanelLeftOpen aria-hidden="true" className="size-4.5" />
            ) : (
              <>
                <PanelLeftClose aria-hidden="true" className="size-4.5" />
                <span>Collapse</span>
              </>
            )}
          </button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex min-h-14 flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-line bg-surface px-4 py-2 shadow-[0_1px_0_rgb(23_43_58/0.03)] md:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              className="rounded-md border border-line bg-surface-raised p-1.5 text-ink md:hidden"
              aria-label="Open navigation"
              aria-expanded={drawerOpen}
              aria-controls="app-sidebar"
              onClick={() => setDrawerOpen(true)}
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
        <main
          id="main"
          // Focusable by script only, so "Skip to content" moves focus (not just scroll) here.
          tabIndex={-1}
          className="relative flex-1 px-4 py-6 focus:outline-none md:px-6"
          aria-busy={pageLoading || undefined}
        >
          {pageLoading && (
            <div
              role="progressbar"
              aria-label="Loading page"
              className="route-progress absolute inset-x-0 top-0 h-0.5 overflow-hidden bg-accent/15"
            >
              <span className="block h-full w-1/3 bg-accent" />
            </div>
          )}
          <Outlet />
        </main>
        <footer className="border-t border-line px-4 py-3 text-xs text-ink-muted md:px-6">
          {liveData
            ? 'Decision support only. Verify operational decisions through your authorized process.'
            : 'Decision support only. All facilities, medicines and records are synthetic.'}
        </footer>
      </div>
    </div>
  );
}
