import { PanelLeftClose, PanelLeftOpen, X } from 'lucide-react';
import { NavLink } from 'react-router';

import { UTILITY_NAV_ITEM, type NavGroup, type NavItem } from './navItems';

const LINK_BASE =
  'focus-on-dark relative flex items-center gap-3 rounded-md px-3 py-1.5 text-sm transition-colors';
const LINK_ACTIVE =
  'bg-sidebar-active font-semibold text-white before:absolute before:inset-y-1.5 before:left-0 before:w-[3px] before:rounded-full before:bg-[#8cc3d6]';
const LINK_IDLE = 'text-white/80 hover:bg-sidebar-hover hover:text-white';

function linkClassName(active: boolean, collapsed: boolean): string {
  return `${LINK_BASE} ${collapsed ? 'md:justify-center md:px-0' : ''} ${
    active ? LINK_ACTIVE : LINK_IDLE
  }`;
}

/** Tooltip only when collapsed, since the visible label is hidden then. */
function linkTitle(label: string, collapsed: boolean, count: number): string | undefined {
  if (!collapsed) return undefined;
  return count > 0 ? `${label} (${count} pending)` : label;
}

function SidebarLink({
  item,
  active,
  collapsed,
  count = 0,
  onNavigate,
}: {
  item: NavItem;
  active: boolean;
  collapsed: boolean;
  count?: number;
  onNavigate: () => void;
}) {
  const Icon = item.icon;
  const showCount = count > 0;
  const hiddenWhenCollapsed = collapsed ? 'md:sr-only' : '';
  return (
    <NavLink
      to={item.to}
      title={linkTitle(item.label, collapsed, count)}
      aria-current={active ? 'page' : undefined}
      onClick={onNavigate}
      className={linkClassName(active, collapsed)}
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
      <span className={`min-w-0 flex-1 truncate ${hiddenWhenCollapsed}`}>
        {item.label}
        {/* Name comes from content (no aria-label), so it always contains the visible text. */}
        {showCount ? <span className="sr-only">, {count} pending</span> : null}
      </span>
      {showCount ? (
        <span
          aria-hidden="true"
          className={`tabular rounded-full bg-white/15 px-1.5 py-px text-[0.7rem] font-semibold text-white ${hiddenWhenCollapsed}`}
        >
          {count}
        </span>
      ) : null}
    </NavLink>
  );
}

interface SidebarProps {
  groups: readonly NavGroup[];
  showUtility: boolean;
  active: NavItem | undefined;
  pendingApprovals: number | undefined;
  collapsed: boolean;
  onToggleCollapsed: () => void;
  drawerOpen: boolean;
  onCloseDrawer: () => void;
}

/** Primary navigation: a drawer on small screens, a collapsible rail from `md` up. */
export function Sidebar({
  groups: visibleGroups,
  showUtility,
  active,
  pendingApprovals,
  collapsed,
  onToggleCollapsed,
  drawerOpen,
  onCloseDrawer: closeDrawer,
}: SidebarProps) {
  const labelHidden = collapsed ? 'md:sr-only' : '';
  return (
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
          onClick={onToggleCollapsed}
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
  );
}
