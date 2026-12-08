import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, apiFetch, apiJson } from '@/api/client';

export { ApiError };

export interface Suggestion {
  id: string;
  entityType: 'client' | 'project';
  aiadRecord: { id: string; name: string };
  sourceRecord: { source: string; sourceId: string; name: string };
  confidence: number;
  reason: string;
}

const SUGGESTIONS = ['mapping', 'suggestions'] as const;

// The list holds client and project suggestions; this screen maps clients only.
export const useSuggestions = () =>
  useQuery({
    queryKey: SUGGESTIONS,
    queryFn: () => apiJson<Suggestion[]>('/api/admin/link-suggestions'),
    select: (all) => all.filter((s) => s.entityType === 'client'),
    retry: false,
  });

export function useDecideSuggestion() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, action }: { id: string; action: 'confirm' | 'reject' }) => {
      const path = `/api/admin/link-suggestions/${encodeURIComponent(id)}/${action}`;
      const response = await apiFetch(path, { method: 'POST' });
      if (!response.ok) throw new ApiError(response.status, path);
    },
    // Refetch on failure too: a 409 or 404 means another Admin changed the list.
    onSettled: () => queryClient.invalidateQueries({ queryKey: SUGGESTIONS }),
  });
}
