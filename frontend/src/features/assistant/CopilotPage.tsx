import { ShieldCheck } from 'lucide-react';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router';

import { Callout } from '../../components/common/Callout';
import { PageHeader } from '../../components/common/PageHeader';
import { StatusBadge } from '../../components/common/StatusBadge';
import { useAssistantStatus } from '../../lib/api/assistant';
import {
  ASSISTANT_MESSAGE_MAX,
  type AssistantContext,
  type AssistantProviderStatus,
} from '../../types/api';
import { ContextPanel, TurnView, type Turn } from './components/Conversation';
import { Composer, EmptyConversation, SuggestedPrompts } from './components/CopilotParts';
import { useConversation } from './useConversation';

const STATUS_TEXT: Record<AssistantProviderStatus, string> = {
  available: 'AI provider connected',
  not_configured: 'Rule-based mode (no AI provider configured)',
  error: 'AI provider unavailable · rule-based answers',
};

function contextFrom(facilityId: string, medicineId: string): AssistantContext | null {
  return facilityId || medicineId
    ? { facility_id: facilityId || null, medicine_id: medicineId || null }
    : null;
}

/** Facility and medicine context, kept in the URL so a link can open the Copilot scoped. */
function useContextParams() {
  const [params, setParams] = useSearchParams();
  const setContext = (changes: { facility_id?: string; medicine_id?: string }) => {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    setParams(next, { replace: true });
  };
  return {
    facilityId: params.get('facility_id') ?? '',
    medicineId: params.get('medicine_id') ?? '',
    setContext,
  };
}

function ProviderBadge({ status }: { status: AssistantProviderStatus | undefined }) {
  if (!status) return null;
  return (
    <StatusBadge
      tone={status === 'available' ? 'success' : 'neutral'}
      label={STATUS_TEXT[status]}
    />
  );
}

/** Provider status of the newest answer, else the status endpoint's. */
function latestProviderStatus(
  turns: Turn[],
  fallback: AssistantProviderStatus | undefined,
): AssistantProviderStatus | undefined {
  return turns.findLast((turn) => turn.response)?.response?.provider_status ?? fallback;
}

export function CopilotPage() {
  const status = useAssistantStatus();
  const { turns, ask, pending } = useConversation();
  const { facilityId, medicineId, setContext } = useContextParams();
  const [draft, setDraft] = useState('');
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  const latestStatus = latestProviderStatus(turns, status.data?.provider_status);
  const prompts = status.data?.suggested_prompts ?? [];

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: 'end', behavior: 'smooth' });
  }, [turns]);

  const submit = (event?: FormEvent) => {
    event?.preventDefault();
    const trimmed = draft.trim();
    if (!trimmed || draft.length > ASSISTANT_MESSAGE_MAX || pending) return;
    ask(trimmed, contextFrom(facilityId, medicineId));
    setDraft('');
  };

  const askPrompt = (prompt: string) => {
    if (pending) return;
    ask(prompt, contextFrom(facilityId, medicineId));
    inputRef.current?.focus();
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="AI Copilot"
        description="Ask questions about stock risks, facility availability and supply-chain recommendations."
        actions={<ProviderBadge status={latestStatus} />}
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
            aria-busy={pending}
            className="flex-1 overflow-y-auto overscroll-contain p-4 lg:max-h-[calc(100vh-320px)]"
          >
            {turns.length === 0 ? (
              <EmptyConversation prompts={prompts} askPrompt={askPrompt} />
            ) : (
              <ol aria-label="Messages" className="space-y-6">
                {turns.map((turn) => (
                  <TurnView
                    key={turn.id}
                    turn={turn}
                    pending={pending}
                    onRetry={(item) => ask(item.question, item.context, item.id)}
                  />
                ))}
              </ol>
            )}
            <div ref={endRef} />
          </div>
          <Composer
            draft={draft}
            setDraft={setDraft}
            submit={submit}
            pending={pending}
            inputRef={inputRef}
          />
        </section>
        <aside className="min-w-0 space-y-4">
          <ContextPanel facilityId={facilityId} medicineId={medicineId} onChange={setContext} />
          {turns.length > 0 && prompts.length > 0 ? (
            <SuggestedPrompts prompts={prompts} askPrompt={askPrompt} pending={pending} />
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
