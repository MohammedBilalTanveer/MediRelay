import { isRouteErrorResponse, Link, useRouteError } from 'react-router';

import { PageHeader } from '../components/common/PageHeader';

/**
 * Route error boundary rendered inside the app shell, so navigation stays available when a
 * page fails to render or its code chunk cannot be loaded (e.g. after a redeploy).
 */
export function RouteErrorPage() {
  const error = useRouteError();
  const detail = isRouteErrorResponse(error)
    ? `${error.status} ${error.statusText}`
    : error instanceof Error
      ? error.message
      : null;
  return (
    <div className="space-y-4">
      <PageHeader title="This page could not be displayed" />
      <div
        role="alert"
        className="max-w-2xl space-y-3 rounded-[var(--radius-card)] border border-critical/40 bg-critical/5 p-5"
      >
        <p className="text-sm font-medium text-critical-ink">
          Something went wrong while showing this page. No demo data was changed.
        </p>
        {detail ? <p className="text-sm break-words text-ink-muted">Details: {detail}</p> : null}
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-white hover:bg-sidebar-active"
          >
            Reload page
          </button>
          <Link
            to="/overview"
            className="rounded-md border border-line bg-surface px-3 py-1.5 text-sm font-medium text-ink hover:bg-surface-muted"
          >
            Go to Overview
          </Link>
        </div>
      </div>
    </div>
  );
}
