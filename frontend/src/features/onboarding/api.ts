import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, apiFetch, apiJson } from '@/api/client';

export type ConfigKey = 'contact' | 'sources' | 'entraGroups' | 'excludedPages';
export type DataKey = 'connectSources' | 'firstImport' | 'reviewClients' | 'standardDashboards';
export type ItemKey = ConfigKey | DataKey;
export type PlannedSource = 'moco' | 'jira' | 'teamos' | 'hubspot' | 'claude' | 'github';

export interface ChecklistItem {
  key: ItemKey;
  kind: 'config' | 'data';
  state: 'done' | 'open';
  // The API sends a link for an open data step. The screen ignores it and maps the key to a route itself.
  href: string | null;
}

export interface Checklist {
  status: 'onboarding' | 'live';
  complete: boolean;
  contactName: string;
  contactEmail: string;
  plannedSources: PlannedSource[];
  excludedPagesReviewed: boolean;
  items: ChecklistItem[];
}

export type ChecklistSave = Partial<Pick<Checklist, 'contactName' | 'contactEmail' | 'plannedSources' | 'excludedPagesReviewed'>>;

const PATH = '/api/admin/onboarding-checklist';
// The tenant is part of the key: a tenant switch never shows the checklist of the previous tenant.
export const checklistKey = (tenantId: string) => ['admin', 'onboarding-checklist', tenantId] as const;

export const useChecklist = (tenantId: string) =>
  useQuery({ queryKey: checklistKey(tenantId), queryFn: () => apiJson<Checklist>(PATH), retry: false });

// The keys of the open configuration items: the items that block a connection (REQ-085).
export const openConfigKeys = (checklist: Checklist): ConfigKey[] =>
  checklist.items.filter((i) => i.kind === 'config' && i.state === 'open').map((i) => i.key as ConfigKey);

export function useSaveChecklist(tenantId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: ChecklistSave) => {
      const response = await apiFetch(PATH, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      if (!response.ok) throw new ApiError(response.status, PATH);
      return (await response.json()) as Checklist;
    },
    onSuccess: (checklist) => queryClient.setQueryData(checklistKey(tenantId), checklist),
  });
}
