import { useState } from 'react';
import { NavLink, Outlet } from 'react-router';

import { useMeta } from '../../lib/api/system';
import { formatDate } from '../../lib/format';
import { ResetDemoControl } from './ResetDemoControl';
import { NAV_ITEMS, type NavItem } from './navItems';

export function AppShell({ navItems = NAV_ITEMS }: { navItems?: NavItem[] }) {
  const meta = useMeta();
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <div className="min-h-screen bg-canvas md:flex">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded focus:bg-surface focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      <aside className="bg-sidebar text-white md:sticky md:top-0 md:h-screen md:w-60 md:shrink-0">
        <div className="flex items-center justify-between px-5 py-4">
          <div>
            <p className="text-sm font-semibold tracking-wide">MediRelay Sentinel</p>
            <p className="text-xs text-white/70">Supply decision support</p>
          </div>
          <button
            type="button"
            className="rounded border border-white/30 px-2 py-1 text-xs md:hidden"
            aria-expanded={menuOpen}
            aria-controls="primary-nav"
            onClick={() => setMenuOpen((open) => !open)}
          >
            Menu
          </button>
        </div>
        <nav
          id="primary-nav"
          aria-label="Primary"
          className={`${menuOpen ? 'block' : 'hidden'} px-3 pb-4 md:block`}
        >
          <ul className="space-y-1">
            {navItems.map((item) => (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  onClick={() => setMenuOpen(false)}
                  className={({ isActive }) =>
                    `block rounded-md px-3 py-2 text-sm ${
                      isActive
                        ? 'bg-sidebar-active font-semibold'
                        : 'text-white/85 hover:bg-white/10'
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-surface px-6 py-3">
          <p className="text-sm text-ink-muted">
            Business date:{' '}
            <span className="font-medium text-ink">
              {meta.data ? formatDate(meta.data.business_date) : '—'}
            </span>
            {meta.data?.business_date_fixed && <span className="ml-1">(fixed for demo)</span>}
          </p>
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <span className="text-ink-muted">Regional Supply Operations</span>
            <ResetDemoControl />
            <span
              role="status"
              className="rounded-md border border-warning/50 bg-warning/10 px-2.5 py-1 text-xs font-semibold tracking-wide text-warning-ink"
            >
              DEMO MODE · SYNTHETIC DATA
            </span>
          </div>
        </header>
        <main id="main" className="flex-1 px-6 py-6">
          <Outlet />
        </main>
        <footer className="border-t border-line px-6 py-3 text-xs text-ink-muted">
          All facilities, medicines and records are synthetic. Decision support only.
        </footer>
      </div>
    </div>
  );
}
