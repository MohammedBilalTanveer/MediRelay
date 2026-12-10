import { CornerDownLeft, ShieldCheck, Sparkles } from 'lucide-react';
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react';
import { useSearchParams } from 'react-router';

import { Callout } from '../../components/common/Callout';
import { PageHeader } from '../../components/common/PageHeader';
import { StatusBadge } from '../../components/common/StatusBadge';
import { useAssistantChat, useAssistantStatus } from '../../lib/api/assistant';
import { ApiError } from '../../lib/api/client';
import {
  ASSISTANT_MESSAGE_MAX,
  type AssistantContext,
  type AssistantProviderStatus,
} from '../../types/api';
import { ContextPanel, TurnView, type Turn } from './components/Conversation';

const STATUS_TEXT: Record<AssistantProviderStatus, string> = {
  available: 'AI provider connected',
  not_configured: 'Rule-based mode (no AI provider configured)',
  error: 'AI provider unavailable · rule-based answers',
};

function chatErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === 'RATE_LIMITED') {
      return 'Too many questions in a short time. Wait a few minutes and retry.';
    }
    if (error.code === 'NETWORK_ERROR') {
      return 'The API is unreachable. Check that the backend is running, then retry.';
    }
    return error.message;
  }
  return 'The question could not be answered. Retry in a moment.';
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
    turns.findLast((turn) => turn.response)?.response?.provider_status ??
    status.data?.provider_status;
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
      setNextId((number) => number + 1);
      setTurns((list) => [...list, { id, question, context }]);
    } else {
      setTurns((list) => list.map((turn) => (turn.id === id ? { id, question, context } : turn)));
    }
    chat.mutate(
      { message: question, context },
      {
        onSuccess: (response) =>
          setTurns((list) => list.map((turn) => (turn.id === id ? { ...turn, response } : turn))),
        onError: (error) =>
          setTurns((list) =>
            list.map((turn) =>
              turn.id === id ? { ...turn, error: chatErrorMessage(error) } : turn,
            ),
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
                    {prompts.map((prompt) => (
                      <li key={prompt}>
                        <button
                          type="button"
                          onClick={() => askPrompt(prompt)}
                          className="h-full w-full rounded-md border border-line bg-white px-3 py-2 text-left text-sm text-ink hover:border-primary/50 hover:bg-primary/5"
                        >
                          {prompt}
                        </button>
                      </li>
                    ))}
                  </ul>
                ) : null}
              </div>
            ) : (
              <ol aria-label="Messages" className="space-y-6">
                {turns.map((turn) => (
                  <TurnView
                    key={turn.id}
                    turn={turn}
                    pending={chat.isPending}
                    onRetry={(item) => ask(item.question, item.context, item.id)}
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
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={onKeyDown}
              placeholder="e.g. Which facility can safely supply ORS to the regional hospital?"
              aria-describedby="copilot-input-hint"
              aria-invalid={tooLong}
              className="block w-full resize-none rounded-md border border-control-border bg-white px-3 py-2 text-sm text-ink focus-visible:outline-2"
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
                {prompts.map((prompt) => (
                  <li key={prompt}>
                    <button
                      type="button"
                      onClick={() => askPrompt(prompt)}
                      disabled={chat.isPending}
                      className="w-full rounded-md px-2 py-1 text-left text-sm text-primary-ink hover:bg-primary/5 disabled:opacity-50"
                    >
                      {prompt}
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
