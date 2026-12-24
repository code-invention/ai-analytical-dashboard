import type { SourceFreshness } from '@/api/freshness';
import type { SourceId } from '@/features/data-sources/api';
import type { WidgetSpec } from '@/generated/widget-spec';
import { hiddenByConnector } from './connectorRule';

export type CatalogSource = 'moco' | 'notion' | 'hubspot' | 'jira' | 'asana';
// The groups of the ready widgets: one for each app, and one for the widgets that join apps.
export type CatalogGroup = CatalogSource | 'joined';

export interface CatalogItem {
  id: string;
  source: CatalogGroup;
  // The apps of a widget that joins apps. A widget of one app has its group as the source.
  sources?: CatalogSource[];
  spec: WidgetSpec;
}

const spec = (
  type: WidgetSpec['type'],
  title: string,
  metric: string,
  dimension: string | null,
  w: number,
  h: number,
): WidgetSpec => ({
  spec_version: 1,
  type,
  title,
  query: { metric, dimensions: dimension ? [dimension] : [] },
  layout: { w, h },
});

// Ready widgets from the synced apps (Tech Lead, 2026-12-15): a user selects a widget and fills
// in no form. The sizes are the ones of the Management Overview.
export const CATALOG: CatalogItem[] = [
  { id: 'hours', source: 'moco', spec: spec('kpi', 'Hours', 'hours', null, 6, 2) },
  { id: 'hours-team', source: 'moco', spec: spec('bar', 'Hours per team', 'hours', 'team', 12, 5) },
  { id: 'hours-person', source: 'moco', spec: spec('bar', 'Hours per person', 'hours', 'person', 12, 5) },
  { id: 'hours-project', source: 'moco', spec: spec('bar', 'Hours per project', 'hours', 'project', 12, 5) },
  { id: 'absence-days', source: 'moco', spec: spec('kpi', 'Absence days', 'absence_days', null, 6, 2) },
  {
    id: 'absence-days-person',
    source: 'moco',
    spec: spec('bar', 'Absence days per person', 'absence_days', 'person', 12, 5),
  },
  { id: 'absence-days-team', source: 'moco', spec: spec('bar', 'Absence days per team', 'absence_days', 'team', 12, 5) },
  { id: 'notion-projects', source: 'notion', spec: spec('kpi', 'Notion projects', 'notion_projects', null, 6, 2) },
  {
    id: 'notion-projects-status',
    source: 'notion',
    spec: spec('bar', 'Notion projects per status', 'notion_projects', 'status', 12, 5),
  },
  {
    id: 'notion-projects-client',
    source: 'notion',
    spec: spec('bar', 'Notion projects per client', 'notion_projects', 'client', 12, 5),
  },
  { id: 'deals', source: 'hubspot', spec: spec('kpi', 'Deals, all stages', 'pipeline', null, 6, 2) },
  { id: 'open-deals', source: 'hubspot', spec: spec('kpi', 'Open deals', 'open_deals', null, 6, 2) },
  { id: 'open-deal-value', source: 'hubspot', spec: spec('kpi', 'Open deal value', 'open_deal_value', null, 6, 2) },
  // The stages show in the order of the pipeline, not by value.
  { id: 'open-deals-stage', source: 'hubspot', spec: spec('bar', 'Open deals per stage', 'open_deals', 'stage', 12, 5) },
  {
    id: 'open-deal-value-stage',
    source: 'hubspot',
    spec: spec('bar', 'Open deal value per stage', 'open_deal_value', 'stage', 12, 5),
  },
  { id: 'deals-owner', source: 'hubspot', spec: spec('table', 'Deals per owner', 'deals_by_status', 'person', 12, 5) },
  {
    id: 'delivery-health',
    source: 'jira',
    spec: spec('table', 'Delivery health per project', 'delivery_health', 'project', 12, 5),
  },
  { id: 'open-tasks', source: 'asana', spec: spec('kpi', 'Open tasks', 'open_tasks', null, 6, 2) },
  { id: 'overdue-tasks', source: 'asana', spec: spec('kpi', 'Overdue tasks', 'overdue_tasks', null, 6, 2) },
  { id: 'open-tasks-project', source: 'asana', spec: spec('bar', 'Open tasks per project', 'open_tasks', 'project', 12, 5) },
  { id: 'tasks-project', source: 'asana', spec: spec('table', 'Tasks per project', 'task_status', 'project', 12, 5) },
  // One row for each AIAD project, with the figures of its linked MOCO, Jira and Asana projects.
  {
    id: 'projects-across-apps',
    source: 'joined',
    sources: ['moco', 'jira', 'asana'],
    spec: spec('table', 'Projects across apps', 'project_overview', 'project', 12, 5),
  },
];

export const CATALOG_SOURCES: CatalogSource[] = ['moco', 'notion', 'hubspot', 'jira', 'asana'];
export const CATALOG_GROUPS: CatalogGroup[] = [...CATALOG_SOURCES, 'joined'];

// The Data sources page and its logos name the Notion source "teamos"; the sync names it "notion".
export const logoSource = (source: CatalogSource): SourceId => (source === 'notion' ? 'teamos' : source);

// A deal metric shows one row per stage or per owner. The owner is a person.
const DEAL_GROUPS = ['stage', 'person'];

// The metrics that the query compiler accepts (backend `METRICS`), for the custom widget form.
// `compare`: a KPI can take a comparison period. `groupBy`: the dimensions of a chart or table.
export const WIDGET_METRICS: { key: string; compare: boolean; groupBy: string[] }[] = [
  { key: 'hours', compare: true, groupBy: ['team', 'person', 'project'] },
  { key: 'billable_ratio', compare: true, groupBy: ['team', 'person', 'project'] },
  // An absence has no project and no client.
  { key: 'absence_days', compare: true, groupBy: ['team', 'person'] },
  { key: 'notion_projects', compare: false, groupBy: ['client', 'status'] },
  { key: 'pipeline', compare: false, groupBy: DEAL_GROUPS },
  { key: 'open_deals', compare: false, groupBy: DEAL_GROUPS },
  { key: 'open_deal_value', compare: false, groupBy: DEAL_GROUPS },
  { key: 'deals_by_status', compare: false, groupBy: DEAL_GROUPS },
  { key: 'delivery_health', compare: false, groupBy: ['project'] },
  { key: 'open_tasks', compare: false, groupBy: ['project'] },
  { key: 'overdue_tasks', compare: false, groupBy: ['project'] },
  { key: 'task_status', compare: false, groupBy: ['project'] },
];

interface FreshnessResult {
  isPending: boolean;
  isError: boolean;
  data: SourceFreshness[] | undefined;
}

// The catalog follows the rule of the dashboard: no Notion, Jira, HubSpot or Asana widget without its connector.
export function availableCatalog(freshness: FreshnessResult): CatalogItem[] {
  return CATALOG.filter((item) => !hiddenByConnector({ sources: item.sources ?? [item.source] }, freshness));
}

// True when the dashboard already shows the same figure in the same form.
export function sameWidget(a: WidgetSpec, b: WidgetSpec): boolean {
  return (
    a.type === b.type &&
    !!a.query.metric &&
    a.query.metric === b.query.metric &&
    (a.query.dimensions?.[0] ?? null) === (b.query.dimensions?.[0] ?? null)
  );
}

// Same packing as `aiad seed-dashboards`: left to right, wrapping at the 12 columns of the grid.
export function packLayout(widgets: { id: string; spec: WidgetSpec }[]) {
  let [x, y, rowH] = [0, 0, 0];
  return widgets.map(({ id, spec: { layout } }) => {
    const [w, h] = [layout?.w ?? 4, layout?.h ?? 3];
    if (x + w > 12) [x, y, rowH] = [0, y + rowH, 0];
    const placed = { widgetId: id, x, y, w, h };
    [x, rowH] = [x + w, Math.max(rowH, h)];
    return placed;
  });
}
