import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiJson } from '@/api/client';
import type { ChatMessage } from './useChatStream';

export interface ChatSession {
  id: string;
  title: string;
  createdAt: string;
}

const listKey = ['chat', 'sessions'] as const;

export function useSessions() {
  return useQuery({
    queryKey: listKey,
    queryFn: () => apiJson<ChatSession[]>('/api/chat/sessions'),
    retry: false,
  });
}

export function useHistory(id: string | null) {
  return useQuery({
    queryKey: ['chat', 'history', id],
    queryFn: async () => {
      const { messages } = await apiJson<{
        messages: {
          role: 'user' | 'assistant';
          text: string;
          sources?: unknown;
          proposals?: unknown[];
          widgets?: unknown[];
        }[];
      }>(`/api/chat/sessions/${id}`);
      return messages.map((m): ChatMessage => ({
        ...m, // `sources` and `proposals` are present only on an answer that has them
        steps: [],
        widgets: m.widgets ?? [], // the charts of the answer
      }));
    },
    enabled: id !== null,
    retry: false,
    gcTime: 0, // the open conversation owns its messages; always reload the saved ones
  });
}

export function useCreateSession() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => apiJson<ChatSession>('/api/chat/sessions', { method: 'POST' }),
    onSuccess: () => client.invalidateQueries({ queryKey: listKey }),
  });
}
