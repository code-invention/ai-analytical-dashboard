// Generated from backend/src/aiad/dashboards/spec.py. Do not edit.

export interface WidgetLayout {
  w?: number;
  h?: number;
}

export interface WidgetQuery {
  metric?: string | null;
  dataset?: string | null;
  ai_query?: true | null;
  dimensions?: string[];
  filters?: Record<string, string | number | boolean | (string | number | boolean | null)[] | null>;
  time_range?: string | null;
  compare_to?: string | null;
  target?: number | null;
}

export interface WidgetSpec {
  spec_version: 1;
  type: "kpi" | "line" | "bar" | "table" | "area" | "donut";
  title: string;
  query: WidgetQuery;
  options?: Record<string, string | number | boolean | null>;
  layout?: WidgetLayout;
}
