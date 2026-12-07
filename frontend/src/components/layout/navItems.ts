import {
  ArrowLeftRight,
  Bot,
  Boxes,
  Building2,
  FlaskConical,
  ClipboardCheck,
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
  type LucideIcon,
} from 'lucide-react';

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
}

/** Only implemented screens are listed (no placeholder pages). */
export const NAV_ITEMS: NavItem[] = [
  { to: '/overview', label: 'Overview', icon: LayoutDashboard },
  { to: '/digital-twin', label: 'Digital Twin', icon: Network },
  { to: '/facilities', label: 'Facilities', icon: Building2 },
  { to: '/inventory', label: 'Inventory', icon: Boxes },
  { to: '/forecasts', label: 'Stockout Forecasts', icon: TrendingDown },
  { to: '/forecasts/accuracy', label: 'Forecast accuracy', icon: Target },
  { to: '/anomalies', label: 'Anomalies', icon: TriangleAlert },
  { to: '/expiry', label: 'Expiry', icon: Hourglass },
  { to: '/redistribution', label: 'Redistribution', icon: ArrowLeftRight },
  { to: '/procurement', label: 'Procurement', icon: ShoppingCart },
  { to: '/equity', label: 'Resource equity', icon: Scale },
  { to: '/simulations', label: 'Crisis Lab', icon: FlaskConical },
  { to: '/copilot', label: 'AI Copilot', icon: Bot },
  { to: '/transfers', label: 'Approvals', icon: ClipboardCheck },
  { to: '/activity', label: 'Activity & Audit', icon: History },
  { to: '/system', label: 'System status', icon: Server },
];

/** Longest-prefix match so `/forecasts/accuracy` does not also highlight `/forecasts`. */
export function activeNavItem(items: NavItem[], pathname: string): NavItem | undefined {
  let best: NavItem | undefined;
  for (const item of items) {
    const matches = pathname === item.to || pathname.startsWith(`${item.to}/`);
    if (matches && (!best || item.to.length > best.to.length)) best = item;
  }
  return best;
}
