import { NavLink } from 'react-router';

const TABS = [
  { to: '/transfers', label: 'Transfers' },
  { to: '/procurement/proposals', label: 'Procurement' },
];

/** Segmented control shared by the two Approvals list pages (plan §13). */
export function ApprovalsTabs() {
  return (
    <nav aria-label="Approval type" className="mb-4">
      <ul className="inline-flex rounded-md border border-line bg-surface-muted p-0.5">
        {TABS.map((tab) => (
          <li key={tab.to}>
            <NavLink
              to={tab.to}
              end
              className={({ isActive }) =>
                `block whitespace-nowrap rounded px-4 py-1.5 text-sm font-medium ${
                  isActive ? 'bg-surface text-ink shadow-sm' : 'text-ink-muted hover:text-ink'
                }`
              }
            >
              {tab.label}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  );
}
