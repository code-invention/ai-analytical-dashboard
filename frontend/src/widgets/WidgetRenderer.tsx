import { lazy, Suspense, useContext, useId, useState } from 'react';
import { createPortal } from 'react-dom';
import { Table2 } from 'lucide-react';
import type { WidgetSpec } from '@/generated/widget-spec';
import { widgetStrings as s } from '@/strings';
import { BasicTable } from './BasicTable';
import { DataTable } from './DataTable';
import { KpiTile } from './KpiTile';
import { DrillValues, type Drill } from './DrillValues';
import { WidgetActionsContext } from './WidgetActions';
import { EmptyWidget, ErrorWidget, LoadingWidget } from './WidgetStates';
import { rowKey, type QueryResult } from './types';

// ECharts is large: load it only when a chart is shown.
const EChart = lazy(() => import('./EChart'));

// `hideTitle`: the host already shows the title as the widget heading (dashboard grid).
export function WidgetRenderer({
  spec,
  widgetId,
  data,
  hideTitle = false,
  status = 'ready',
  onRetry,
  notConnected = false,
  globalFilters,
  drill,
  updating = false,
  context,
}: {
  spec: WidgetSpec;
  // With the global filters: lets a large table ask the API for one page (REQ-025).
  widgetId?: string;
  data: QueryResult;
  hideTitle?: boolean;
  // The host owns the query: it passes the state and the retry (re-runs the query).
  status?: 'ready' | 'loading' | 'error';
  onRetry?: () => void;
  notConnected?: boolean;
  // Set by hosts that own global filters: shows "Export CSV" on table widgets (REQ-025).
  globalFilters?: unknown;
  // Set by hosts with a drill-down panel: a value of the widget opens it (REQ-028).
  drill?: Drill;
  // The old result stays on screen while a new one loads: show a cue and mark the widget busy (REQ-076).
  updating?: boolean;
  // What the figure of a KPI covers, for example the period of the date filter.
  context?: string;
}) {
  const titleId = useId();
  const [asTable, setAsTable] = useState(false);
  // The frame of a dashboard widget offers a place next to its title for the controls of the widget.
  const actionsSlot = useContext(WidgetActionsContext);
  const ready = status === 'ready';
  const empty = data.rows.length === 0;
  // The API takes `selected` only with a dimension: a KPI drills on its total, a bar or table on a value.
  const grouped = !!spec.query.dimensions?.length;
  // A KPI tile shows the first row, so a KPI with a dimension drills on the dimension value of that row.
  const kpiDrill = drill && (spec.type === 'kpi' || !grouped) ? drill : undefined;
  const valueDrill = drill && grouped && spec.type !== 'kpi' ? drill : undefined;
  // `undefined`: nothing to drill on (a row without a key); `null`: no dimension, so no `selected`.
  const kpiSelected = grouped ? rowKey(data, 0) : null;
  const chartType = spec.type === 'kpi' || spec.type === 'table' ? null : spec.type;

  const actions = (
    <>
      {updating && ready && (
        <span role="status" className="ml-auto flex items-center gap-1.5 text-caption text-text-secondary">
          <span
            aria-hidden="true"
            className="size-3.5 animate-spin rounded-full border-2 border-current border-t-transparent motion-reduce:animate-none"
          />
          {s.updating}
        </span>
      )}
      {chartType && ready && !empty && (
        <button
          type="button"
          aria-pressed={asTable}
          aria-label={s.showAsTable}
          title={s.showAsTable}
          onClick={() => setAsTable((v) => !v)}
          className={`flex size-7 shrink-0 items-center justify-center rounded-sm border focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-action-primary ${
            asTable
              ? 'border-info-border bg-bg-brand-subtle text-info-fg'
              : 'border-transparent text-text-muted hover:bg-bg-muted hover:text-text-primary'
          }`}
        >
          <Table2 aria-hidden="true" className="size-4" strokeWidth={1.75} />
        </button>
      )}
    </>
  );

  return (
    <section
      aria-labelledby={hideTitle ? undefined : titleId}
      aria-label={hideTitle ? spec.title : undefined}
      aria-busy={updating && ready ? true : undefined}
      // The host frame already draws the card when it shows the title; the widget then fills the frame.
      className={
        hideTitle ? 'flex min-h-full flex-col' : 'rounded-lg border border-border-default bg-bg-surface p-4 shadow-card'
      }
    >
      {actionsSlot && hideTitle ? (
        createPortal(actions, actionsSlot)
      ) : (
        <header className={`mb-3 flex items-center justify-between gap-2${hideTitle ? ' min-h-7' : ''}`}>
          {hideTitle ? (
            <span />
          ) : (
            <h2 id={titleId} className="text-subhead text-text-primary">
              {spec.title}
            </h2>
          )}
          {actions}
        </header>
      )}
      {status === 'loading' && <LoadingWidget type={spec.type} />}
      {status === 'error' && <ErrorWidget onRetry={onRetry} />}
      {ready && empty && <EmptyWidget notConnected={notConnected} />}
      {ready && !empty && spec.type === 'kpi' && (
        <KpiTile
          data={data}
          title={spec.title}
          target={spec.query.target}
          compareTo={spec.query.compare_to}
          context={context}
          onDrill={
            kpiDrill && kpiSelected !== undefined
              ? () => kpiDrill.onSelect(kpiSelected, grouped ? String(data.rows[0]?.[0] ?? '') : undefined)
              : undefined
          }
        />
      )}
      {ready && !empty && spec.type === 'table' && (
        <DataTable
          data={data}
          caption={spec.title}
          drill={valueDrill}
          widgetId={widgetId}
          exportRequest={globalFilters ? { query: spec.query, globalFilters } : undefined}
        />
      )}
      {ready &&
        !empty &&
        chartType &&
        (asTable ? (
          <BasicTable data={data} caption={spec.title} />
        ) : (
          <Suspense fallback={<LoadingWidget type={chartType} />}>
            <EChart
              type={chartType}
              data={data}
              label={s.chartLabel(chartType, spec.title)}
              onSelect={chartType === 'bar' && valueDrill ? valueDrill.onSelect : undefined}
              fill={hideTitle}
              options={{ stacked: spec.options?.stacked === true, horizontal: spec.options?.horizontal === true }}
            />
          </Suspense>
        ))}
      {ready && !empty && chartType === 'bar' && !asTable && valueDrill && (
        <DrillValues data={data} drill={valueDrill} />
      )}
    </section>
  );
}
