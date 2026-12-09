import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, apiFetch, apiJson } from '@/api/client';

export interface UnmatchedPerson {
  id: string;
  name: string;
  email: string | null;
  sources: string[];
}
export interface Identity {
  source: string;
  externalId: string;
}

const KEY = ['mapping', 'people', 'unmatched'] as const;

export const useUnmatchedPeople = () =>
  useQuery({
    queryKey: KEY,
    queryFn: () => apiJson<UnmatchedPerson[]>('/api/admin/people/unmatched'),
    retry: false,
  });

// A 404 means the person is gone; a 422 means a sync has not stored one of the identities yet.
export function useSetIdentities() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ personId, identities }: { personId: string; identities: Identity[] }) => {
      const path = `/api/admin/people/${encodeURIComponent(personId)}/identities`;
      const response = await apiFetch(path, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ identities }),
      });
      if (!response.ok) throw new ApiError(response.status, path);
    },
    // Reload also after a failure: a 404 means another Admin changed the list.
    onSettled: () => queryClient.invalidateQueries({ queryKey: KEY }),
  });
}
