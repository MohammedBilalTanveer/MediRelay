import type { ReactNode } from 'react';

import { StatusBadge } from '../../components/common/StatusBadge';
import { ApiError } from '../../lib/api/client';
import { useHealth, useMeta } from '../../lib/api/system';
import { formatDate, formatTime } from '../../lib/format';

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return 'Unexpected error while contacting the API.';
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line py-3 last:border-b-0">
      <dt className="text-sm text-ink-muted">{label}</dt>
      <dd className="text-sm font-medium">{children}</dd>
    </div>
  );
}

function Card({ title, id, children }: { title: string; id: string; children: ReactNode }) {
  return (
    <section
      aria-labelledby={id}
      className="rounded-[var(--radius-card)] border border-line bg-surface p-5 shadow-sm"
    >
      <h2 id={id} className="mb-2 text-base font-semibold">
        {title}
      </h2>
      {children}
    </section>
  );
}

function ServicesCard() {
  const health = useHealth();

  let content: ReactNode;
  if (health.isPending) {
    content = (
      <p role="status" className="py-3 text-sm text-ink-muted">
        Checking services…
      </p>
    );
  } else if (health.isError) {
    content = (
      <div role="alert" className="space-y-3 py-3">
        <StatusBadge tone="critical" label="API unreachable" />
        <p className="text-sm text-ink-muted">{errorMessage(health.error)}</p>
        <button
          type="button"
          onClick={() => void health.refetch()}
          className="rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-white hover:bg-sidebar-active"
        >
          Retry
        </button>
      </div>
    );
  } else {
    const dbOk = health.data.database === 'ok';
    content = (
      <>
        <dl>
          <Row label="Backend API">
            <StatusBadge tone="success" label="Operational" />
          </Row>
          <Row label="Database">
            <StatusBadge
              tone={dbOk ? 'success' : 'critical'}
              label={dbOk ? 'Connected' : 'Unavailable'}
            />
          </Row>
        </dl>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-ink-muted">
          <span className="tabular">Last checked {formatTime(health.dataUpdatedAt)}</span>
          <button
            type="button"
            onClick={() => void health.refetch()}
            disabled={health.isFetching}
            className="rounded-md border border-line bg-surface px-2.5 py-1 font-medium text-primary hover:bg-surface-muted disabled:opacity-60"
          >
            {health.isFetching ? 'Checking…' : 'Check again'}
          </button>
        </div>
      </>
    );
  }

  return (
    <Card title="Services" id="services-heading">
      {content}
    </Card>
  );
}

function EnvironmentCard() {
  const meta = useMeta();

  let content: ReactNode;
  if (meta.isPending) {
    content = (
      <p role="status" className="py-3 text-sm text-ink-muted">
        Loading environment…
      </p>
    );
  } else if (meta.isError) {
    content = (
      <p role="alert" className="py-3 text-sm text-critical">
        Environment details unavailable: {errorMessage(meta.error)}
      </p>
    );
  } else {
    const data = meta.data;
    content = (
      <dl>
        <Row label="Business date">
          <span className="tabular">{formatDate(data.business_date)}</span>{' '}
          {data.business_date_fixed && (
            <span className="text-ink-muted">(fixed for deterministic demo)</span>
          )}
        </Row>
        <Row label="Mode">
          <StatusBadge
            tone={data.demo_mode ? 'info' : 'neutral'}
            label={data.demo_mode ? 'Demo' : 'Standard'}
          />
        </Row>
        <Row label="AI Copilot provider">
          <StatusBadge
            tone={data.ai_provider_status === 'available' ? 'success' : 'neutral'}
            label={
              data.ai_provider_status === 'available'
                ? 'Configured'
                : 'Not configured (fallback mode)'
            }
          />
        </Row>
        <Row label="API version">
          <span className="tabular">{data.version}</span>
        </Row>
      </dl>
    );
  }

  return (
    <Card title="Environment" id="environment-heading">
      {content}
    </Card>
  );
}

export function SystemStatusPage() {
  const meta = useMeta();

  return (
    <div className="min-h-screen bg-canvas">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:rounded-md focus:bg-surface focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      <header className="bg-sidebar text-white">
        <div className="mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-3 px-6 py-4">
          <p className="text-lg font-semibold tracking-tight">MediRelay Sentinel</p>
          <span className="rounded-md border border-white/30 px-2 py-0.5 text-xs font-medium">
            Synthetic data prototype
          </span>
        </div>
      </header>
      <main id="main" className="mx-auto max-w-4xl space-y-6 px-6 py-8">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">System status</h1>
          <p className="mt-1 max-w-2xl text-sm text-ink-muted">
            Foundation check: confirms the web app can reach the API and its database. Operational
            pages (network overview, inventory, forecasts, redistribution) are added in later
            milestones.
          </p>
        </div>
        <div className="grid gap-6 md:grid-cols-2">
          <ServicesCard />
          <EnvironmentCard />
        </div>
        {meta.data && (
          <p className="rounded-md border border-info/30 bg-info/10 px-4 py-3 text-sm text-ink">
            {meta.data.data_notice}
          </p>
        )}
      </main>
    </div>
  );
}
