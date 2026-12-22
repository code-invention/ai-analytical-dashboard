import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { Layout } from 'react-grid-layout/core';
import { apiFetch, apiJson, ApiError } from '@/api/client';
import type { WidgetSpec } from '@/generated/widget-spec';
import { packLayout } from './catalog';

export interface DashboardWidget {
  id: string;
  spec: WidgetSpec;
  x: number;
  y: number;
  // Data sources of the widget metric; a missing field counts as not gated.
  sources?: string[];
  // The SELECT of a widget on an AI query (`spec.query.ai_query`), for "Show query".
  sql?: string | null;
}

export function useSaveLayout(dashboardId: string) {
  return useMutation({
    // Same scope runs saves one after another, so the server ends on the last layout.
    scope: { id: `layout-${dashboardId}` },
    mutationFn: async (layout: Layout) => {
      const path = `/api/dashboards/${encodeURIComponent(dashboardId)}/layout`;
      const body = layout.map(({ i, x, y, w, h }) => ({
        widgetId: i,
        x,
        y,
        w,
        h,
      }));
      const response = await apiFetch(path, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      if (!response.ok) throw new ApiError(response.status, path);
    },
  });
}

export interface Dashboard {
  id: string;
  title: string;
  editable: boolean;
  widgets: DashboardWidget[];
}

export function useDashboard(id: string) {
  return useQuery({
    queryKey: ['dashboards', id],
    queryFn: () => apiJson<Dashboard>(`/api/dashboards/${encodeURIComponent(id)}`),
    retry: false,
  });
}

export interface DashboardSummary {
  id: string;
  title: string;
  kind: 'own' | 'shared';
  editable: boolean;
  prebuilt: boolean;
}

const listKey = ['dashboards'] as const;

export function useDashboards() {
  return useQuery({
    queryKey: listKey,
    queryFn: () => apiJson<DashboardSummary[]>('/api/dashboards'),
    retry: false,
  });
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
});

export function useCreateDashboard() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (title: string) => apiJson<Dashboard>('/api/dashboards', json('POST', { title })),
    onSuccess: () => client.invalidateQueries({ queryKey: listKey }),
  });
}

const pathOf = (id: string) => `/api/dashboards/${encodeURIComponent(id)}`;

async function send(path: string, init: RequestInit): Promise<void> {
  const response = await apiFetch(path, init);
  if (!response.ok) throw new ApiError(response.status, path);
}

// How a new dashboard starts: as a copy of a dashboard the user can open, or with ready widgets.
export type DashboardStart = { kind: 'copy'; sourceId: string } | { kind: 'widgets'; specs: WidgetSpec[] };

export function useStartDashboard() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({ title, start }: { title: string; start: DashboardStart }) => {
      if (start.kind === 'copy') {
        const copy = await apiJson<Dashboard>(`${pathOf(start.sourceId)}/copy`, { method: 'POST' });
        return apiJson<Dashboard>(pathOf(copy.id), json('PUT', { title }));
      }
      const created = await apiJson<Dashboard>('/api/dashboards', json('POST', { title }));
      const added: DashboardWidget[] = [];
      // One after another: the server puts each new widget below the last one.
      for (const spec of start.specs) {
        added.push(await apiJson<DashboardWidget>(`${pathOf(created.id)}/widgets`, json('POST', spec)));
      }
      if (added.length > 0) await send(`${pathOf(created.id)}/layout`, json('PUT', packLayout(added)));
      return created;
    },
    // Also after a failure: a dashboard that a later step left half made shows in the list.
    onSettled: () => client.invalidateQueries({ queryKey: listKey }),
  });
}

export function useRenameDashboard(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (title: string) => apiJson<Dashboard>(pathOf(id), json('PUT', { title })),
    // The key of the list is the prefix of the key of the dashboard: both load again.
    onSuccess: () => client.invalidateQueries({ queryKey: listKey }),
  });
}

export function useDeleteDashboard(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => send(pathOf(id), { method: 'DELETE' }),
    // Only the list: the page of the deleted dashboard is still open and must not load it again.
    onSuccess: () => client.invalidateQueries({ queryKey: listKey, exact: true }),
  });
}

export function useRemoveWidget(dashboardId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (widgetId: string) => send(`/api/widgets/${encodeURIComponent(widgetId)}`, { method: 'DELETE' }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['dashboards', dashboardId] }),
  });
}

export function useAddWidget(dashboardId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (spec: WidgetSpec) =>
      apiJson<DashboardWidget>(`/api/dashboards/${encodeURIComponent(dashboardId)}/widgets`, json('POST', spec)),
    onSuccess: () => client.invalidateQueries({ queryKey: ['dashboards', dashboardId] }),
  });
}

export function useShareDashboard(dashboardId: string) {
  return useMutation({
    mutationFn: async (userIds: string[]) => {
      const path = `/api/dashboards/${encodeURIComponent(dashboardId)}/shares`;
      const response = await apiFetch(path, json('POST', { userIds }));
      if (!response.ok) throw new ApiError(response.status, path);
    },
  });
}
