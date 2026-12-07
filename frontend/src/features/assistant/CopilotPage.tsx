import { Bot, CornerDownLeft, RotateCcw, ShieldCheck, Sparkles, User, Wrench } from 'lucide-react';
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react';
import { Link, useSearchParams } from 'react-router';

import { Callout } from '../../components/common/Callout';
import { fieldClass, linkClass } from '../../components/common/DataTable';
import { medicineLabel } from '../../components/common/labels';
import { PageHeader } from '../../components/common/PageHeader';
import { StatusBadge } from '../../components/common/StatusBadge';
import { useAssistantChat, useAssistantStatus } from '../../lib/api/assistant';
import { ApiError } from '../../lib/api/client';
import { useFacilities, useMedicines } from '../../lib/api/inventory';
import { formatDate } from '../../lib/format';
import {
  ASSISTANT_MESSAGE_MAX,
  type AssistantChatResponse,
  type AssistantContext,
  type AssistantEvidence,
  type AssistantProviderStatus,
} from '../../types/api';

interface Turn {
  id: number;
  question: string;
  context: AssistantContext | null;
  response?: AssistantChatResponse;
  error?: string;
}

const STATUS_TEXT: Record<AssistantProviderStatus, string> = {
  available: 'AI provider connected',
  not_configured: 'Rule-based mode (no AI provider configured)',
  error: 'AI provider unavailable · rule-based answers',
};

function chatErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === 'RATE_LIMITED')
      return 'Too many questions in a short time. Wait a few minutes and retry.';
    if (error.code === 'NETWORK_ERROR')
      return 'The API is unreachable. Check that the backend is running, then retry.';
    return error.message;
  }
  return 'The question could not be answered. Retry in a moment.';
}

/** Links only for entity types that have a detail page; others are covered by answer links. */
function evidenceHref(e: AssistantEvidence): string | null {
  if (!e.entity_id) return null;
  if (e.entity_type === 'facility') return `/facilities/${e.entity_id}`;
  if (e.entity_type === 'inventory_batch') return `/inventory/batches/${e.entity_id}`;
  return null;
}

function formatValue(value: AssistantEvidence['value']): string {
  if (value === null) return 'Not available';
  if (typeof value === 'number') return value.toLocaleString('en-GB');
  return value;
}

function AnswerCard({ response }: { response: AssistantChatResponse }) {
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
            {response.warnings.map((w) => (
              <li key={w.code}>{w.message}</li>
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
              {response.evidence.map((e, i) => {
                const href = evidenceHref(e);
                return (
                  <tr key={`${e.label}-${i}`} className="border-t border-line">
                    <td className="px-3 py-1.5">
                      {href ? (
                        <Link to={href} className={linkClass}>
                          {e.label}
                        </Link>
                      ) : (
                        e.label
                      )}
                    </td>
                    <td className="tabular px-3 py-1.5 text-right font-medium">
                      {formatValue(e.value)}
                    </td>
                    <td className="whitespace-nowrap px-3 py-1.5 text-ink-muted">
                      {formatDate(e.as_of)}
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
          {response.links.map((l) => (
            <Link
              key={`${l.path}-${l.label}`}
              to={l.path}
              className="rounded-full border border-primary/30 bg-primary/5 px-3 py-1 text-xs font-medium text-primary-ink hover:bg-primary/10"
            >
              {l.label}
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
            {response.tool_calls.map((c, i) => (
              <li key={`${c.tool}-${i}`} className="list-disc">
                <code className="font-mono text-ink">{c.tool}</code> — {c.output_summary}
              </li>
            ))}
          </ul>
        </details>
      ) : null}
    </div>
  );
}

function TurnView({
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

function ContextPanel({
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
          onChange={(e) => onChange({ facility_id: e.target.value })}
          className={fieldClass}
        >
          <option value="">No facility selected</option>
          {facilities.data?.items.map((f) => (
            <option key={f.id} value={f.id}>
              {f.code} · {f.name}
            </option>
          ))}
        </select>
      </label>
      <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
        Medicine
        <select
          value={medicineId}
          onChange={(e) => onChange({ medicine_id: e.target.value })}
          className={fieldClass}
        >
          <option value="">No medicine selected</option>
          {medicines.data?.items.map((m) => (
            <option key={m.id} value={m.id}>
              {medicineLabel(m)}
            </option>
          ))}
        </select>
      </label>
    </section>
  );
}

export function CopilotPage() {
  const status = useAssistantStatus();
  const chat = useAssistantChat();
  const [params, setParams] = useSearchParams();
  const facilityId = params.get('facility_id') ?? '';
  const medicineId = params.get('medicine_id') ?? '';
  const [draft, setDraft] = useState('');
  const [turns, setTurns] = useState<Turn[]>([]);
  const [nextId, setNextId] = useState(1);
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  const latestStatus =
    turns.findLast((t) => t.response)?.response?.provider_status ?? status.data?.provider_status;
  const prompts = status.data?.suggested_prompts ?? [];
  const trimmed = draft.trim();
  const tooLong = draft.length > ASSISTANT_MESSAGE_MAX;

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: 'end', behavior: 'smooth' });
  }, [turns]);

  const setContext = (changes: { facility_id?: string; medicine_id?: string }) => {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    setParams(next, { replace: true });
  };

  const ask = (question: string, context: AssistantContext | null, reuseId?: number) => {
    const id = reuseId ?? nextId;
    if (reuseId === undefined) {
      setNextId((n) => n + 1);
      setTurns((list) => [...list, { id, question, context }]);
    } else {
      setTurns((list) => list.map((t) => (t.id === id ? { id, question, context } : t)));
    }
    chat.mutate(
      { message: question, context },
      {
        onSuccess: (response) =>
          setTurns((list) => list.map((t) => (t.id === id ? { ...t, response } : t))),
        onError: (error) =>
          setTurns((list) =>
            list.map((t) => (t.id === id ? { ...t, error: chatErrorMessage(error) } : t)),
          ),
      },
    );
  };

  const currentContext = (): AssistantContext | null =>
    facilityId || medicineId
      ? { facility_id: facilityId || null, medicine_id: medicineId || null }
      : null;

  const submit = (event?: FormEvent) => {
    event?.preventDefault();
    if (!trimmed || tooLong || chat.isPending) return;
    ask(trimmed, currentContext());
    setDraft('');
  };

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit();
    }
  };

  const askPrompt = (prompt: string) => {
    if (chat.isPending) return;
    ask(prompt, currentContext());
    inputRef.current?.focus();
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="AI Copilot"
        description="Ask questions about stock risks, facility availability and supply-chain recommendations."
        actions={
          latestStatus ? (
            <StatusBadge
              tone={latestStatus === 'available' ? 'success' : 'neutral'}
              label={STATUS_TEXT[latestStatus]}
            />
          ) : null
        }
      />

      <Callout title="Read-only assistant on synthetic data">
        Answers are built from backend calculations; every figure comes from a tool result shown as
        evidence. The Copilot cannot create, approve, dispatch or change anything, and it gives no
        clinical advice. Use the linked pages to act.
      </Callout>

      <div className="grid min-w-0 gap-4 lg:grid-cols-[minmax(0,1fr)_300px]">
        <section
          aria-label="Conversation"
          className="flex min-h-[520px] min-w-0 flex-col rounded-[var(--radius-card)] border border-line bg-surface shadow-sm"
        >
          <div
            aria-live="polite"
            aria-busy={chat.isPending}
            className="flex-1 overflow-y-auto overscroll-contain p-4 lg:max-h-[calc(100vh-320px)]"
          >
            {turns.length === 0 ? (
              <div className="mx-auto max-w-lg py-8 text-center">
                <span className="mx-auto mb-3 flex size-10 items-center justify-center rounded-full bg-primary/10 text-primary-ink">
                  <Sparkles aria-hidden="true" className="size-5" />
                </span>
                <h2 className="text-base font-semibold text-ink">Ask about the supply network</h2>
                <p className="mt-1 text-sm text-ink-muted">
                  Try a suggested question, or ask about stockouts, expiry, redistribution,
                  procurement or a what-if scenario.
                </p>
                {prompts.length > 0 ? (
                  <ul className="mt-4 grid gap-2 sm:grid-cols-2">
                    {prompts.map((p) => (
                      <li key={p}>
                        <button
                          type="button"
                          onClick={() => askPrompt(p)}
                          className="h-full w-full rounded-md border border-line bg-white px-3 py-2 text-left text-sm text-ink hover:border-primary/50 hover:bg-primary/5"
                        >
                          {p}
                        </button>
                      </li>
                    ))}
                  </ul>
                ) : null}
              </div>
            ) : (
              <ol aria-label="Messages" className="space-y-6">
                {turns.map((t) => (
                  <TurnView
                    key={t.id}
                    turn={t}
                    pending={chat.isPending}
                    onRetry={(turn) => ask(turn.question, turn.context, turn.id)}
                  />
                ))}
              </ol>
            )}
            <div ref={endRef} />
          </div>

          <form onSubmit={submit} className="border-t border-line bg-white p-3">
            <label htmlFor="copilot-input" className="sr-only">
              Ask the Copilot
            </label>
            <textarea
              id="copilot-input"
              ref={inputRef}
              rows={2}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={onKeyDown}
              placeholder="e.g. Which facility can safely supply ORS to the regional hospital?"
              aria-describedby="copilot-input-hint"
              aria-invalid={tooLong}
              className="block w-full resize-none rounded-md border border-line bg-white px-3 py-2 text-sm text-ink focus-visible:outline-2"
            />
            <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
              <p id="copilot-input-hint" className="flex items-center gap-1 text-xs text-ink-muted">
                <CornerDownLeft aria-hidden="true" className="size-3" />
                Enter to send · Shift+Enter for a new line ·{' '}
                <span className={tooLong ? 'font-medium text-critical-ink' : ''}>
                  {draft.length}/{ASSISTANT_MESSAGE_MAX}
                </span>
              </p>
              <button
                type="submit"
                disabled={!trimmed || tooLong || chat.isPending}
                className="rounded-md bg-primary px-4 py-1.5 text-sm font-medium text-white hover:bg-sidebar-active disabled:cursor-not-allowed disabled:opacity-50"
              >
                {chat.isPending ? 'Answering…' : 'Send'}
              </button>
            </div>
          </form>
        </section>

        <aside className="min-w-0 space-y-4">
          <ContextPanel facilityId={facilityId} medicineId={medicineId} onChange={setContext} />
          {turns.length > 0 && prompts.length > 0 ? (
            <section
              aria-labelledby="copilot-prompts"
              className="space-y-2 rounded-[var(--radius-card)] border border-line bg-surface p-4"
            >
              <h2 id="copilot-prompts" className="text-sm font-semibold text-ink">
                Suggested questions
              </h2>
              <ul className="space-y-1.5">
                {prompts.map((p) => (
                  <li key={p}>
                    <button
                      type="button"
                      onClick={() => askPrompt(p)}
                      disabled={chat.isPending}
                      className="w-full rounded-md px-2 py-1 text-left text-sm text-primary-ink hover:bg-primary/5 disabled:opacity-50"
                    >
                      {p}
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}
          <section className="flex gap-2.5 rounded-[var(--radius-card)] border border-line bg-surface p-4 text-xs text-ink-muted">
            <ShieldCheck aria-hidden="true" className="size-4 shrink-0 text-secondary-ink" />
            <p>
              Your question is sent only to this demo’s backend. The provider key, if any, stays on
              the server. Answers can be wrong; confirm figures on the linked pages.
            </p>
          </section>
        </aside>
      </div>
    </div>
  );
}
