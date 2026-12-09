import { Bot, RotateCcw, User, Wrench } from 'lucide-react';
import { Link } from 'react-router';

import { Callout } from '../../../components/common/Callout';
import { fieldClass, linkClass } from '../../../components/common/DataTable';
import { medicineLabel } from '../../../components/common/labels';
import { StatusBadge } from '../../../components/common/StatusBadge';
import { useFacilities, useMedicines } from '../../../lib/api/inventory';
import { formatDate } from '../../../lib/format';
import type {
  AssistantChatResponse,
  AssistantContext,
  AssistantEvidence,
} from '../../../types/api';

export interface Turn {
  id: number;
  question: string;
  context: AssistantContext | null;
  response?: AssistantChatResponse;
  error?: string;
}

function evidenceHref(evidence: AssistantEvidence): string | null {
  if (!evidence.entity_id) return null;
  if (evidence.entity_type === 'facility') {
    return `/facilities/${evidence.entity_id}`;
  }
  if (evidence.entity_type === 'inventory_batch') {
    return `/inventory/batches/${evidence.entity_id}`;
  }
  return null;
}

function formatValue(value: AssistantEvidence['value']): string {
  if (value === null) return 'Not available';
  if (typeof value === 'number') return value.toLocaleString('en-GB');
  return value;
}

export function AnswerCard({ response }: { response: AssistantChatResponse }) {
  const isLlm = response.mode === 'llm';
  return (
    <div className="min-w-0 space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <StatusBadge
          tone={isLlm ? 'info' : 'neutral'}
          label={isLlm ? 'AI answer · backend tool data' : 'Rule-based answer · no AI model used'}
        />
        {response.intent ? (
          <span className="text-xs text-ink-muted">
            Topic: {response.intent.replaceAll('_', ' ')}
          </span>
        ) : null}
      </div>
      <p className="whitespace-pre-line break-words text-sm leading-relaxed text-ink">
        {response.answer}
      </p>
      {response.warnings.length > 0 ? (
        <Callout tone="warning" title="Check before relying on this answer">
          <ul className="list-disc space-y-0.5 pl-5">
            {response.warnings.map((warning) => (
              <li key={warning.code}>{warning.message}</li>
            ))}
          </ul>
        </Callout>
      ) : null}
      {response.evidence.length > 0 ? (
        <div className="relative overflow-x-auto overscroll-x-contain rounded-md border border-line">
          <table className="w-full min-w-[420px] text-sm">
            <caption className="sr-only">Supporting values returned by backend tools</caption>
            <thead className="bg-canvas text-left text-xs uppercase tracking-wide text-ink-muted">
              <tr>
                <th scope="col" className="px-3 py-1.5 font-semibold">
                  Evidence
                </th>
                <th scope="col" className="px-3 py-1.5 text-right font-semibold">
                  Value
                </th>
                <th scope="col" className="px-3 py-1.5 font-semibold">
                  As of
                </th>
              </tr>
            </thead>
            <tbody>
              {response.evidence.map((item, index) => {
                const href = evidenceHref(item);
                return (
                  <tr key={`${item.label}-${index}`} className="border-t border-line">
                    <td className="px-3 py-1.5">
                      {href ? (
                        <Link to={href} className={linkClass}>
                          {item.label}
                        </Link>
                      ) : (
                        item.label
                      )}
                    </td>
                    <td className="tabular px-3 py-1.5 text-right font-medium">
                      {formatValue(item.value)}
                    </td>
                    <td className="whitespace-nowrap px-3 py-1.5 text-ink-muted">
                      {formatDate(item.as_of)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : null}
      {response.links.length > 0 ? (
        <nav aria-label="Open related pages" className="flex flex-wrap gap-2">
          {response.links.map((item) => (
            <Link
              key={`${item.path}-${item.label}`}
              to={item.path}
              className="rounded-full border border-primary/30 bg-primary/5 px-3 py-1 text-xs font-medium text-primary-ink hover:bg-primary/10"
            >
              {item.label}
            </Link>
          ))}
        </nav>
      ) : null}
      {response.tool_calls.length > 0 ? (
        <details className="text-xs text-ink-muted">
          <summary className="flex cursor-pointer items-center gap-1.5 font-medium">
            <Wrench aria-hidden="true" className="size-3.5" />
            Backend tools used ({response.tool_calls.length})
          </summary>
          <ul className="mt-1.5 space-y-1 pl-5">
            {response.tool_calls.map((call, index) => (
              <li key={`${call.tool}-${index}`} className="list-disc">
                <code className="font-mono text-ink">{call.tool}</code> — {call.output_summary}
              </li>
            ))}
          </ul>
        </details>
      ) : null}
    </div>
  );
}

export function TurnView({
  turn,
  pending,
  onRetry,
}: {
  turn: Turn;
  pending: boolean;
  onRetry: (turn: Turn) => void;
}) {
  return (
    <li className="space-y-3">
      <div className="flex justify-end gap-2.5">
        <p className="max-w-[85%] whitespace-pre-line break-words rounded-lg rounded-tr-sm bg-primary px-3.5 py-2 text-sm text-white">
          {turn.question}
        </p>
        <span
          aria-hidden="true"
          className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-full bg-line text-ink-muted"
        >
          <User className="size-4" />
        </span>
      </div>
      <div className="flex gap-2.5">
        <span
          aria-hidden="true"
          className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-full bg-sidebar text-white"
        >
          <Bot className="size-4" />
        </span>
        <div className="min-w-0 flex-1 rounded-lg rounded-tl-sm border border-line bg-white px-4 py-3 shadow-sm">
          <h3 className="sr-only">Copilot answer</h3>
          {turn.response ? (
            <AnswerCard response={turn.response} />
          ) : turn.error ? (
            <div role="alert" className="space-y-2">
              <p className="text-sm font-medium text-critical-ink">{turn.error}</p>
              <button
                type="button"
                onClick={() => onRetry(turn)}
                disabled={pending}
                className="inline-flex items-center gap-1.5 rounded-md border border-line bg-surface px-2.5 py-1 text-sm font-medium text-ink hover:bg-canvas disabled:opacity-50"
              >
                <RotateCcw aria-hidden="true" className="size-3.5" />
                Retry
              </button>
            </div>
          ) : (
            <p role="status" className="flex items-center gap-2 text-sm text-ink-muted">
              <span className="size-2 animate-pulse rounded-full bg-primary motion-reduce:animate-none" />
              Checking backend data…
            </p>
          )}
        </div>
      </div>
    </li>
  );
}

export function ContextPanel({
  facilityId,
  medicineId,
  onChange,
}: {
  facilityId: string;
  medicineId: string;
  onChange: (changes: { facility_id?: string; medicine_id?: string }) => void;
}) {
  const facilities = useFacilities({ page_size: 100 });
  const medicines = useMedicines({ page_size: 100 });
  return (
    <section
      aria-labelledby="copilot-context"
      className="space-y-3 rounded-[var(--radius-card)] border border-line bg-surface p-4"
    >
      <div>
        <h2 id="copilot-context" className="text-sm font-semibold text-ink">
          Question context
        </h2>
        <p className="text-xs text-ink-muted">
          Optional. Questions such as “why is this facility at risk?” use these selections.
        </p>
      </div>
      <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
        Facility
        <select
          value={facilityId}
          onChange={(event) => onChange({ facility_id: event.target.value })}
          className={fieldClass}
        >
          <option value="">No facility selected</option>
          {facilities.data?.items.map((facility) => (
            <option key={facility.id} value={facility.id}>
              {facility.code} · {facility.name}
            </option>
          ))}
        </select>
      </label>
      <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
        Medicine
        <select
          value={medicineId}
          onChange={(event) => onChange({ medicine_id: event.target.value })}
          className={fieldClass}
        >
          <option value="">No medicine selected</option>
          {medicines.data?.items.map((medicine) => (
            <option key={medicine.id} value={medicine.id}>
              {medicineLabel(medicine)}
            </option>
          ))}
        </select>
      </label>
    </section>
  );
}
