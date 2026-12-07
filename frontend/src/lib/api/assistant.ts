import { useMutation, useQuery } from '@tanstack/react-query';

import type { AssistantChatRequest, AssistantChatResponse, AssistantStatus } from '../../types/api';
import { apiRequest } from './client';

export const assistantKeys = {
  status: ['assistant', 'status'] as const,
};

export function fetchAssistantStatus(): Promise<AssistantStatus> {
  return apiRequest('/api/v1/assistant/status');
}

/** Read-only: the backend answers from allowlisted tools and never changes demo data. */
export function sendAssistantMessage(body: AssistantChatRequest): Promise<AssistantChatResponse> {
  return apiRequest('/api/v1/assistant/chat', { method: 'POST', json: body });
}

export function useAssistantStatus() {
  return useQuery({ queryKey: assistantKeys.status, queryFn: fetchAssistantStatus });
}

export function useAssistantChat() {
  return useMutation({ mutationFn: sendAssistantMessage });
}
