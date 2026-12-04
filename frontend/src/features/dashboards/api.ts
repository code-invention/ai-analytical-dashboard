import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { Layout } from 'react-grid-layout/core';
import { apiFetch, apiJson, ApiError } from '@/api/client';
import type { WidgetSpec } from '@/generated/widget-spec';

export interface DashboardWidget {
  id: string;
  spec: WidgetSpec;
  x: number;
  y: number;
  // Data sources of the widget metric; a missing field counts as not gated.
  sources?: string[];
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
