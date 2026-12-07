import { Info, Menu, PanelLeftClose, PanelLeftOpen, X } from 'lucide-react';
import { useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router';

import { useMeta } from '../../lib/api/system';
import { formatDate } from '../../lib/format';
import { ResetDemoControl } from './ResetDemoControl';
import { activeNavItem, NAV_ITEMS, type NavItem } from './navItems';

export const SIDEBAR_STORAGE_KEY = 'medirelay.sidebar.collapsed';

function readCollapsed(): boolean {
  try {
    return window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === 'true';
  } catch {
    return false;
  }
}

export function AppShell({ navItems = NAV_ITEMS }: { navItems?: NavItem[] }) {
  const meta = useMeta();
  const location = useLocation();
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const [drawerOpen, setDrawerOpen] = useState(false);

  useEffect(() => {
    try {
      window.localStorage.setItem(SIDEBAR_STORAGE_KEY, String(collapsed));
    } catch {
      /* storage unavailable: preference simply is not persisted */
    }
  }, [collapsed]);

  // Close the mobile drawer on Escape.
  useEffect(() => {
    if (!drawerOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setDrawerOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [drawerOpen]);

  const active = activeNavItem(navItems, location.pathname);
  const pageTitle = active?.label ?? 'MediRelay Sentinel';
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
          onClick={() => setDrawerOpen(false)}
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
            onClick={() => setDrawerOpen(false)}
          >
            <X aria-hidden="true" className="size-5" />
          </button>
        </div>

        <nav id="primary-nav" aria-label="Primary" className="flex-1 overflow-y-auto px-2 pb-4">
          <ul className="space-y-0.5">
            {navItems.map((item) => {
              const isActive = active?.to === item.to;
              const Icon = item.icon;
              return (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    title={collapsed ? item.label : undefined}
                    aria-current={isActive ? 'page' : undefined}
                    onClick={() => setDrawerOpen(false)}
                    className={`focus-on-dark flex items-center gap-3 rounded-md px-3 py-2 text-sm ${
                      collapsed ? 'md:justify-center md:px-0' : ''
                    } ${
                      isActive
                        ? 'bg-sidebar-active font-semibold'
                        : 'text-white/85 hover:bg-white/10'
                    }`}
                  >
                    <Icon aria-hidden="true" className="size-4.5 shrink-0" />
                    <span className={labelHidden}>{item.label}</span>
                  </NavLink>
                </li>
              );
            })}
          </ul>
        </nav>

        <div className="hidden border-t border-white/10 p-2 md:block">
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
        <header className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-line bg-surface px-4 py-2 md:px-6">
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
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-ink">{pageTitle}</p>
              <p className="text-xs text-ink-muted">
                Business date:{' '}
                <span className="font-medium text-ink">
                  {meta.data ? formatDate(meta.data.business_date) : '—'}
                </span>
                {meta.data?.business_date_fixed && <span className="ml-1">(fixed for demo)</span>}
                <span className="mx-1.5" aria-hidden="true">
                  ·
                </span>
                <span>Regional Supply Operations</span>
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <ResetDemoControl />
            <span
              role="status"
              className="rounded-md border border-warning/50 bg-warning/10 px-2.5 py-1 text-xs font-semibold tracking-wide text-warning-ink"
            >
              DEMO MODE · SYNTHETIC DATA
            </span>
          </div>
        </header>
        <div className="flex items-center gap-2 border-b border-line bg-surface-muted px-4 py-1 text-xs text-ink-muted md:px-6">
          <Info aria-hidden="true" className="size-3.5 shrink-0" />
          <p>Synthetic demo environment — no real hospital data or shipments</p>
        </div>
        <main id="main" className="flex-1 px-4 py-5 md:px-6">
          <Outlet />
        </main>
        <footer className="border-t border-line px-4 py-3 text-xs text-ink-muted md:px-6">
          Decision support only. All facilities, medicines and records are synthetic.
        </footer>
      </div>
    </div>
  );
}
