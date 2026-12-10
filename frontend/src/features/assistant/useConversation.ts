import { useState } from 'react';

import { useAssistantChat } from '../../lib/api/assistant';
import { ApiError } from '../../lib/api/client';
import type { AssistantContext } from '../../types/api';
import type { Turn } from './components/Conversation';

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

/**
 * Conversation turns and the chat mutation. `ask` appends a turn, or replaces turn `reuseId`
 * when retrying, then records the answer or a readable error on that turn.
 */
export function useConversation() {
  const chat = useAssistantChat();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [nextId, setNextId] = useState(1);

  const setTurn = (id: number, update: (turn: Turn) => Turn) =>
    setTurns((list) => list.map((turn) => (turn.id === id ? update(turn) : turn)));

  const ask = (question: string, context: AssistantContext | null, reuseId?: number) => {
    const id = reuseId ?? nextId;
    if (reuseId === undefined) {
      setNextId((number) => number + 1);
      setTurns((list) => [...list, { id, question, context }]);
    } else {
      setTurn(id, () => ({ id, question, context }));
    }
    chat.mutate(
      { message: question, context },
      {
        onSuccess: (response) => setTurn(id, (turn) => ({ ...turn, response })),
        onError: (error) => setTurn(id, (turn) => ({ ...turn, error: chatErrorMessage(error) })),
      },
    );
  };

  return { turns, ask, pending: chat.isPending };
}
