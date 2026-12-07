export interface NavItem {
  to: string;
  label: string;
}

/** Only implemented screens are listed; later milestones add theirs (no placeholder pages). */
export const NAV_ITEMS: NavItem[] = [
  { to: '/facilities', label: 'Facilities' },
  { to: '/inventory', label: 'Inventory' },
  { to: '/system', label: 'System status' },
];
