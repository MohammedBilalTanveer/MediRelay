import { CornerDownLeft, Sparkles } from 'lucide-react';
import type { FormEvent, KeyboardEvent, RefObject } from 'react';

import { ASSISTANT_MESSAGE_MAX } from '../../../types/api';

/** First-run state: what the Copilot can answer, with one-click suggested questions. */
export function EmptyConversation({
  prompts,
  askPrompt,
}: {
  prompts: readonly string[];
  askPrompt: (prompt: string) => void;
}) {
  return (
    <div className="mx-auto max-w-lg py-8 text-center">
      <span className="mx-auto mb-3 flex size-10 items-center justify-center rounded-full bg-primary/10 text-primary-ink">
        <Sparkles aria-hidden="true" className="size-5" />
      </span>
      <h2 className="text-base font-semibold text-ink">Ask about the supply network</h2>
      <p className="mt-1 text-sm text-ink-muted">
        Try a suggested question, or ask about stockouts, expiry, redistribution, procurement or a
        what-if scenario.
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
  );
}

/** Message box: Enter sends, Shift+Enter adds a line; length is checked against the contract. */
export function Composer({
  draft,
  setDraft,
  submit,
  pending,
  inputRef,
}: {
  draft: string;
  setDraft: (value: string) => void;
  submit: (event?: FormEvent) => void;
  pending: boolean;
  inputRef: RefObject<HTMLTextAreaElement | null>;
}) {
  const trimmed = draft.trim();
  const tooLong = draft.length > ASSISTANT_MESSAGE_MAX;
  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit();
    }
  };
  return (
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
          disabled={!trimmed || tooLong || pending}
          className="rounded-md bg-primary px-4 py-1.5 text-sm font-medium text-white hover:bg-sidebar-active disabled:cursor-not-allowed disabled:opacity-50"
        >
          {pending ? 'Answering…' : 'Send'}
        </button>
      </div>
    </form>
  );
}

/** Suggested questions beside an ongoing conversation. */
export function SuggestedPrompts({
  prompts,
  askPrompt,
  pending,
}: {
  prompts: readonly string[];
  askPrompt: (prompt: string) => void;
  pending: boolean;
}) {
  return (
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
              disabled={pending}
              className="w-full rounded-md px-2 py-1 text-left text-sm text-primary-ink hover:bg-primary/5 disabled:opacity-50"
            >
              {prompt}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
