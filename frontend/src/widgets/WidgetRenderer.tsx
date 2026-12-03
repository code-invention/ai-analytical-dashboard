import { lazy, Suspense, useId, useState } from 'react';
import type { WidgetSpec } from '@/generated/widget-spec';
import { widgetStrings as s } from '@/strings';
import { BasicTable } from './BasicTable';
import { KpiTile } from './KpiTile';
import type { QueryResult } from './types';

// ECharts is large: load it only when a chart is shown.
const EChart = lazy(() => import('./EChart'));

// `hideTitle`: the host already shows the title as the widget heading (dashboard grid).
export function WidgetRenderer({
  spec,
  data,
  hideTitle = false,
}: {
  spec: WidgetSpec;
  data: QueryResult;
  hideTitle?: boolean;
}) {
  const titleId = useId();
  const [asTable, setAsTable] = useState(false);
  const chartType = spec.type === 'line' || spec.type === 'bar' ? spec.type : null;

  return (
    <section
      aria-labelledby={hideTitle ? undefined : titleId}
      aria-label={hideTitle ? spec.title : undefined}
      className="rounded-xs border p-4"
    >
      <header className="mb-2 flex items-center justify-between gap-2">
        {hideTitle ? (
          <span />
        ) : (
          <h2 id={titleId} className="text-lg font-semibold">
            {spec.title}
          </h2>
        )}
        {chartType && data.rows.length > 0 && (
          <button
            type="button"
            aria-pressed={asTable}
            onClick={() => setAsTable((v) => !v)}
            className="rounded-xs border px-2 py-1 text-sm"
          >
            {s.showAsTable}
          </button>
        )}
      </header>
      {spec.type === 'kpi' && <KpiTile data={data} target={spec.query.target} />}
      {spec.type === 'table' && <BasicTable data={data} caption={spec.title} />}
      {chartType &&
        (asTable || data.rows.length === 0 ? (
          <BasicTable data={data} caption={spec.title} />
        ) : (
          <Suspense fallback={<p role="status">{s.loadingChart}</p>}>
            <EChart type={chartType} data={data} label={s.chartLabel(chartType, spec.title)} />
          </Suspense>
        ))}
    </section>
  );
}
