import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { apiJson } from '@/api/client';

export { ApiError } from '@/api/client';

export type SourceName = 'moco' | 'jira' | 'teamos' | 'hubspot' | 'asana';

export interface NoLinkedRecord {
  status: 'no_linked_record';
}

export type Section<T> = NoLinkedRecord | ({ status: 'ok' } & T);

export interface Client360 {
  clientId: string;
  name: string;
  links: { source: SourceName; sourceId: string; name: string | null; url?: string | null }[];
  hours: Section<{
    total: number;
    persons: { personId: string; name: string; hours: number }[];
  }>;
  deals: Section<{
    deals: {
      id: string;
      name: string;
      stage: string | null;
      amount: number | null;
      currency: string;
      closeDate: string | null;
    }[];
  }>;
  delivery: Section<{
    projects: {
      projectId: string;
      name: string;
      openIssues: number;
      overdueIssues: number;
      overdueShare: number | null;
      sprintCompletion: number | null;
      openBugs: number;
    }[];
  }>;
  // The Asana projects that link to a project of the client. An older response lacks the field.
  tasks?: Section<{
    // A task of two linked projects is in two project rows, and once in the totals.
    totals: { openTasks: number; overdueTasks: number };
    projects: {
      projectId: string;
      name: string;
      openTasks: number;
      overdueTasks: number;
      completedTasks: number;
    }[];
  }>;
  teamos: Section<{
    projects: {
      projectId: string;
      name: string;
      status: string | null;
      url: string | null;
      lastEditedAt: string | null;
      // Older mocks and responses may lack both; the UI treats them as null and empty.
      startDate?: string | null;
      links?: Partial<Record<ProjectLinkKey, string>>;
      overview?: string | null;
      successCriteria?: string | null;
      businessValue?: string | null;
      // Older mocks and responses lack it too; a missing field shows no table (AIAD-399).
      team?: { role: string | null; name: string | null; responsibilities: string | null }[] | null;
    }[];
  }>;
}

export const PROJECT_LINK_KEYS = [
  'prd',
  'figma',
  'githubBackend',
  'githubFrontend',
  'board',
  'sharedFolder',
  'teamsChannel',
] as const;
export type ProjectLinkKey = (typeof PROJECT_LINK_KEYS)[number];

export function useClient360(clientId: string) {
  return useQuery({
    queryKey: ['client360', clientId],
    queryFn: () => apiJson<Client360>(`/api/clients/${encodeURIComponent(clientId)}/360`),
    retry: false,
  });
}

export interface ClientSummary {
  id: string;
  name: string;
}

// The server filters by name; an empty text lists every client.
export function useClientList(q: string) {
  return useQuery({
    queryKey: ['clients', q],
    queryFn: () => apiJson<ClientSummary[]>(`/api/clients${q ? `?q=${encodeURIComponent(q)}` : ''}`),
    placeholderData: keepPreviousData,
    retry: false,
  });
}
