import { useMutation, useQuery } from '@tanstack/react-query';
import type { Layout } from 'react-grid-layout/core';
import { apiFetch, apiJson, ApiError } from '@/api/client';
import type { WidgetSpec } from '@/generated/widget-spec';

export interface DashboardWidget {
  id: string;
  spec: WidgetSpec;
  x: number;
  y: number;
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
