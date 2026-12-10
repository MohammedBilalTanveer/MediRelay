import type { AdminUser } from '../../lib/api/adminUsers';
import { formatDate, statusLabel } from './adminAccess';

interface AccountsTableProps {
  users: AdminUser[];
  total: number;
  selectedId: string | null;
  page: number;
  pageCount: number;
  onSelect: (user: AdminUser) => void;
  onPageChange: (page: number) => void;
  onRefresh: () => void;
}

export function AccountsTable({
  users,
  total,
  selectedId,
  page,
  pageCount,
  onSelect,
  onPageChange,
  onRefresh,
}: AccountsTableProps) {
  return (
    <section
      aria-labelledby="accounts-heading"
      className="overflow-hidden rounded-xl border border-line bg-surface"
    >
      <div className="flex items-center justify-between border-b border-line px-4 py-3">
        <div>
          <h2 id="accounts-heading" className="font-semibold text-ink">
            Accounts
          </h2>
          <p className="text-xs text-ink-muted">{total} matching accounts</p>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          className="rounded-md border border-line px-3 py-1.5 text-sm font-medium text-ink hover:bg-surface-subtle"
        >
          Refresh
        </button>
      </div>
      {users.length === 0 ? (
        <p className="p-5 text-sm text-ink-muted">No accounts match this status.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[36rem] text-left text-sm">
            <thead className="bg-surface-subtle text-xs uppercase tracking-wide text-ink-muted">
              <tr>
                <th scope="col" className="px-4 py-2.5">
                  Account
                </th>
                <th scope="col" className="px-4 py-2.5">
                  Status
                </th>
                <th scope="col" className="px-4 py-2.5">
                  Role
                </th>
                <th scope="col" className="px-4 py-2.5">
                  Created
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {users.map((user) => (
                <tr
                  key={user.id}
                  className={selectedId === user.id ? 'bg-primary/5' : 'hover:bg-surface-subtle'}
                >
                  <td className="px-4 py-3">
                    <button
                      type="button"
                      aria-pressed={selectedId === user.id}
                      onClick={() => onSelect(user)}
                      className="text-left focus-visible:outline-primary"
                    >
                      <span className="block font-semibold text-ink">{user.display_name}</span>
                      <span className="block break-all text-xs text-ink-muted">{user.email}</span>
                    </button>
                  </td>
                  <td className="px-4 py-3 capitalize text-ink">{statusLabel(user.status)}</td>
                  <td className="px-4 py-3 text-ink">{user.role_code ?? 'Unassigned'}</td>
                  <td className="px-4 py-3 text-ink-muted">{formatDate(user.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="flex items-center justify-between border-t border-line px-4 py-3 text-sm">
        <span className="text-ink-muted">
          Page {page} of {pageCount}
        </span>
        <div className="flex gap-2">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => onPageChange(page - 1)}
            className="rounded-md border border-line px-3 py-1.5 text-ink disabled:opacity-50"
          >
            Previous
          </button>
          <button
            type="button"
            disabled={page >= pageCount}
            onClick={() => onPageChange(page + 1)}
            className="rounded-md border border-line px-3 py-1.5 text-ink disabled:opacity-50"
          >
            Next
          </button>
        </div>
      </div>
    </section>
  );
}
