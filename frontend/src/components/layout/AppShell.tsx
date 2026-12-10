import { useCallback, useEffect, useState } from 'react';
import { Outlet, useLocation, useNavigation } from 'react-router';

import { useAuth } from '../../app/useAuth';
import { useDashboardSummary } from '../../lib/api/analytics';
import { useMeta } from '../../lib/api/system';
import { activeNavItem, visibleNavigation } from './navItems';
import { Sidebar } from './Sidebar';
import { TopBar } from './TopBar';
import { useEscapeKey } from './useEscapeKey';

export const SIDEBAR_STORAGE_KEY = 'medirelay.sidebar.collapsed';

function readCollapsed(): boolean {
  try {
    return window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === 'true';
  } catch {
    return false;
  }
}

/** Sidebar collapsed state, persisted in localStorage when it is available. */
function useSidebarCollapsed(): [boolean, () => void] {
  const [collapsed, setCollapsed] = useState(readCollapsed);
  useEffect(() => {
    try {
      window.localStorage.setItem(SIDEBAR_STORAGE_KEY, String(collapsed));
    } catch {
      /* storage unavailable: preference simply is not persisted */
    }
  }, [collapsed]);
  const toggle = useCallback(() => setCollapsed((value) => !value), []);
  return [collapsed, toggle];
}

const APP_TITLE = 'MediRelay Sentinel';

function useDocumentTitle(pageLabel: string | undefined): void {
  useEffect(() => {
    document.title = pageLabel ? `${pageLabel} · ${APP_TITLE}` : APP_TITLE;
  }, [pageLabel]);
}

function AppMain({ pageLoading }: { pageLoading: boolean }) {
  return (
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
  );
}

function AppFooter({ liveData }: { liveData: boolean }) {
  return (
    <footer className="border-t border-line px-4 py-3 text-xs text-ink-muted md:px-6">
      {liveData
        ? 'Decision support only. Verify operational decisions through your authorized process.'
        : 'Decision support only. All facilities, medicines and records are synthetic.'}
    </footer>
  );
}

export function AppShell() {
  const { auth } = useAuth();
  const meta = useMeta();
  const liveData = meta.data?.app_data_mode === 'live';
  const summary = useDashboardSummary();
  const location = useLocation();
  const pageLoading = useNavigation().state === 'loading';
  const [collapsed, toggleCollapsed] = useSidebarCollapsed();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const closeDrawer = useCallback(() => setDrawerOpen(false), []);
  const openDrawer = useCallback(() => setDrawerOpen(true), []);
  useEscapeKey(drawerOpen, closeDrawer);

  const {
    groups: visibleGroups,
    showUtility,
    linkable,
  } = visibleNavigation(auth?.user.permissions ?? []);
  const active = activeNavItem(linkable, location.pathname);
  useDocumentTitle(active?.label);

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

      <Sidebar
        groups={visibleGroups}
        showUtility={showUtility}
        active={active}
        pendingApprovals={summary.data?.kpis?.pending_approvals}
        collapsed={collapsed}
        onToggleCollapsed={toggleCollapsed}
        drawerOpen={drawerOpen}
        onCloseDrawer={closeDrawer}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar drawerOpen={drawerOpen} onOpenDrawer={openDrawer} />
        <AppMain pageLoading={pageLoading} />
        <AppFooter liveData={liveData} />
      </div>
    </div>
  );
}
