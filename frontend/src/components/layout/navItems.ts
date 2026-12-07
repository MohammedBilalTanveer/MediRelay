export interface NavItem {
  to: string;
  label: string;
}

/** Only implemented screens are listed; later milestones add theirs (no placeholder pages). */
export const NAV_ITEMS: NavItem[] = [
  { to: '/overview', label: 'Overview' },
  { to: '/digital-twin', label: 'Digital Twin' },
  { to: '/facilities', label: 'Facilities' },
  { to: '/inventory', label: 'Inventory' },
  { to: '/forecasts', label: 'Stockout Forecasts' },
  { to: '/expiry', label: 'Expiry' },
  { to: '/redistribution', label: 'Redistribution' },
  { to: '/procurement', label: 'Procurement' },
  { to: '/transfers', label: 'Approvals' },
  { to: '/activity', label: 'Activity & Audit' },
  { to: '/system', label: 'System status' },
];
