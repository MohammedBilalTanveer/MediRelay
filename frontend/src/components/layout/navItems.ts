import {
  ArrowLeftRight,
  Bot,
  Boxes,
  Building2,
  ClipboardCheck,
  FlaskConical,
  History,
  Hourglass,
  LayoutDashboard,
  Network,
  Scale,
  Server,
  ShoppingCart,
  Target,
  TrendingDown,
  TriangleAlert,
  Users,
  type LucideIcon,
} from 'lucide-react';

import { permissionForPath } from '../../app/routePermissions';

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  /** Shows the pending-approvals count badge. */
  badge?: 'pendingApprovals';
}

export interface NavGroup {
  label: string;
  items: NavItem[];
}

/**
 * Sidebar information architecture (Upgrade plan §4). Route paths are unchanged so deep
 * links keep working; only labels and grouping changed.
 */
export const NAV_GROUPS: NavGroup[] = [
  {
    label: 'Monitor',
    items: [
      { to: '/overview', label: 'Overview', icon: LayoutDashboard },
      { to: '/facilities', label: 'Facilities', icon: Building2 },
      { to: '/inventory', label: 'Inventory', icon: Boxes },
    ],
  },
  {
    label: 'Intelligence',
    items: [
      { to: '/forecasts', label: 'Stockout Forecasts', icon: TrendingDown },
      { to: '/forecasts/accuracy', label: 'Forecast Accuracy', icon: Target },
      { to: '/anomalies', label: 'Demand Anomalies', icon: TriangleAlert },
      { to: '/expiry', label: 'Expiry Intelligence', icon: Hourglass },
      { to: '/equity', label: 'Resource Equity', icon: Scale },
    ],
  },
  {
    label: 'Actions',
    items: [
      { to: '/redistribution', label: 'Redistribution', icon: ArrowLeftRight },
      { to: '/procurement', label: 'Procurement', icon: ShoppingCart },
      { to: '/transfers', label: 'Approvals', icon: ClipboardCheck, badge: 'pendingApprovals' },
    ],
  },
  {
    label: 'Simulation',
    items: [
      { to: '/digital-twin', label: 'Digital Twin', icon: Network },
      { to: '/simulations', label: 'Crisis Lab', icon: FlaskConical },
    ],
  },
  { label: 'Assist', items: [{ to: '/copilot', label: 'AI Copilot', icon: Bot }] },
  {
    label: 'Governance',
    items: [
      { to: '/activity', label: 'Audit Trail', icon: History },
      { to: '/users', label: 'User Administration', icon: Users },
    ],
  },
];

/** Utility item kept apart near the bottom of the sidebar. */
export const UTILITY_NAV_ITEM: NavItem = { to: '/system', label: 'System Status', icon: Server };

/** Every navigable item in sidebar order (groups, then the utility item). */
export const NAV_ITEMS: NavItem[] = [...NAV_GROUPS.flatMap((g) => g.items), UTILITY_NAV_ITEM];

/** Longest-prefix match so `/forecasts/accuracy` does not also highlight `/forecasts`. */
export function activeNavItem(items: NavItem[], pathname: string): NavItem | undefined {
  let best: NavItem | undefined;
  for (const item of items) {
    const matches = pathname === item.to || pathname.startsWith(`${item.to}/`);
    if (matches && (!best || item.to.length > best.to.length)) best = item;
  }
  return best;
}

function permitted(item: NavItem, permissions: readonly string[]): boolean {
  const requiredPermission = permissionForPath(item.to);
  return !requiredPermission || permissions.includes(requiredPermission);
}

/** Navigation groups and utility link the account may open; the backend still enforces access. */
export function visibleNavigation(permissions: readonly string[]) {
  const groups = NAV_GROUPS.map((group) => ({
    ...group,
    items: group.items.filter((item) => permitted(item, permissions)),
  })).filter((group) => group.items.length > 0);
  const items = groups.flatMap((group) => group.items);
  const showUtility = permitted(UTILITY_NAV_ITEM, permissions);
  return { groups, showUtility, linkable: showUtility ? [...items, UTILITY_NAV_ITEM] : items };
}
