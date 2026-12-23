import { useEffect, useRef, useState, type FormEvent } from 'react';
import { ArrowLeft, Check, CircleAlert, Plus, SlidersHorizontal } from 'lucide-react';
import { useFreshness } from '@/api/freshness';
import { Button } from '@/components/ui/button';
import { IconTile } from '@/components/ui/icon-tile';
import { SourceLogo } from '@/features/data-sources/SourceLogo';
import { WidgetTypeIcon } from '@/widgets/WidgetTypeIcon';
import type { WidgetSpec } from '@/generated/widget-spec';
import { dashboardStrings as s, metricLabel } from '@/strings';
import { DatasetSource, type WidgetSource } from '@/features/uploads/DatasetSource';
import { useAddWidget, useDashboard } from './api';
import {
  availableCatalog,
  CATALOG_SOURCES,
  logoSource,
  sameWidget,
  WIDGET_METRICS,
  type CatalogItem,
} from './catalog';
import { cn } from '@/lib/utils';
import { Dialog, dialogFooter } from './Dialog';
import { catalogStrings as cs } from './strings';

const field =
  'mt-1 block h-9 w-full rounded-md border border-border-control bg-bg-surface px-3 shadow-xs hover:border-border-strong aria-[invalid=true]:border-error-border';
const footer = cn(dialogFooter, 'justify-between');

interface ViewProps {
  dashboardId: string;
  onClose: () => void;
  onSwitch: () => void;
}

// The ready widgets come first: one click adds a widget with live data. The form for a custom
// widget (a target, a comparison period, an uploaded dataset) is one step away.
export function AddWidgetDialog({ dashboardId, onClose }: { dashboardId: string; onClose: () => void }) {
  const [view, setView] = useState<'ready' | 'custom' | 'back'>('ready');
  return (
    <Dialog title={s.addWidgetTitle} onClose={onClose} size="lg">
      {view === 'custom' ? (
        <CustomWidgetForm dashboardId={dashboardId} onClose={onClose} onSwitch={() => setView('back')} />
      ) : (
        <ReadyWidgets dashboardId={dashboardId} onClose={onClose} onSwitch={() => setView('custom')} returned={view === 'back'} />
      )}
    </Dialog>
  );
}

function ReadyWidgets({ dashboardId, onClose, onSwitch, returned }: ViewProps & { returned: boolean }) {
  const dashboard = useDashboard(dashboardId);
  const freshness = useFreshness();
  const add = useAddWidget(dashboardId);
  const [added, setAdded] = useState<string[]>([]);
  const [status, setStatus] = useState('');
  const customButton = useRef<HTMLButtonElement>(null);
  // The view replaced the form that had the focus: keep the focus in the dialog.
  useEffect(() => {
    if (returned) customButton.current?.focus();
  }, [returned]);

  const items = availableCatalog(freshness);
  const present = (item: CatalogItem) =>
    added.includes(item.id) || (dashboard.data?.widgets ?? []).some((w) => sameWidget(w.spec, item.spec));

  function addItem(item: CatalogItem) {
    if (add.isPending || present(item)) return;
    setStatus('');
    add.mutate(item.spec, {
      onSuccess: () => {
        setAdded((now) => [...now, item.id]);
        setStatus(cs.addedStatus(item.spec.title));
      },
    });
  }

  return (
    <div className="space-y-5">
      <p className="text-body text-text-secondary">{cs.intro}</p>
      {CATALOG_SOURCES.map((source) => {
        const group = items.filter((i) => i.source === source);
        if (group.length === 0) return null;
        return (
          <section key={source} aria-label={cs.sources[source]}>
            <h3 className="mb-2 flex items-center gap-2 font-mono text-overline uppercase text-text-muted">
              <SourceLogo source={logoSource(source)} size="sm" />
              {cs.sources[source]}
            </h3>
            <ul className="divide-y divide-border-subtle overflow-hidden rounded-lg border border-border-default">
              {group.map((item) => {
                const on = present(item);
                return (
                  <li key={item.id} className="flex items-center justify-between gap-3 px-3 py-2.5 transition-colors hover:bg-bg-subtle">
                    <span className="flex min-w-0 items-center gap-3">
                      <IconTile tone={on ? 'neutral' : 'brand'} size="md">
                        <WidgetTypeIcon type={item.spec.type} />
                      </IconTile>
                      <span className="min-w-0">
                        <span className="block truncate text-label text-text-primary">{item.spec.title}</span>
                        <span className="block text-caption text-text-muted">{s.types[item.spec.type]}</span>
                      </span>
                    </span>
                    {/* The button stays in the page after the click, so the focus stays in the dialog. */}
                    <Button
                      type="button"
                      size="sm"
                      variant={on ? 'ghost' : 'secondary'}
                      aria-label={on ? cs.addedLabel(item.spec.title) : cs.addLabel(item.spec.title)}
                      aria-disabled={on || add.isPending || undefined}
                      onClick={() => addItem(item)}
                      className={on ? 'text-success-fg' : undefined}
                    >
                      {on ? (
                        <Check aria-hidden="true" className="size-3.5" />
                      ) : (
                        <Plus aria-hidden="true" className="size-3.5 text-text-muted" />
                      )}
                      {on ? cs.added : cs.add}
                    </Button>
                  </li>
                );
              })}
            </ul>
          </section>
        );
      })}
      <p role="status" className="sr-only">
        {status}
      </p>
      {add.isError && (
        <p role="alert" className="text-error-fg">
          {s.addFailed}
        </p>
      )}
      <div className={footer}>
        <Button ref={customButton} type="button" variant="ghost" onClick={onSwitch}>
          <SlidersHorizontal aria-hidden="true" className="size-4 text-text-muted" strokeWidth={1.75} />
          {cs.custom}
        </Button>
        <Button type="button" onClick={onClose}>
          {cs.done}
        </Button>
      </div>
    </div>
  );
}

// The forms that this form offers. An area chart and a donut need data of a fixed shape:
// only the AI chat builds them, with a check of the data.
const FORM_TYPES = ['kpi', 'line', 'bar', 'table'] as const;

function CustomWidgetForm({ dashboardId, onClose, onSwitch }: ViewProps) {
  const add = useAddWidget(dashboardId);
  const [title, setTitle] = useState('');
  const [type, setType] = useState<WidgetSpec['type']>('kpi');
  const [metric, setMetric] = useState('');
  const [groupBy, setGroupBy] = useState('');
  const [source, setSource] = useState<WidgetSource>('metric');
  const [dataset, setDataset] = useState('');
  const [compareTo, setCompareTo] = useState('');
  const [target, setTarget] = useState('');
  const [targetInvalid, setTargetInvalid] = useState(false);
  const titleInput = useRef<HTMLInputElement>(null);
  useEffect(() => titleInput.current?.focus(), []);

  const chosen = WIDGET_METRICS.find((m) => m.key === metric);
  // A snapshot metric has no time axis, so it cannot take a comparison period.
  const supportsCompare = chosen?.compare === true;
  // A KPI is one number; a chart or a table can show one row per team, person or project.
  const dimensions = type === 'kpi' ? [] : (chosen?.groupBy ?? []);

  function submit(event: FormEvent) {
    event.preventDefault();
    const kpi = type === 'kpi';
    const targetValue = target.trim() === '' ? null : Number(target);
    if (source === 'metric' && kpi && targetValue !== null && !Number.isFinite(targetValue)) {
      setTargetInvalid(true);
      return;
    }
    const query =
      source === 'dataset'
        ? { dataset }
        : {
            metric,
            ...(dimensions.includes(groupBy) && { dimensions: [groupBy] }),
            ...(kpi && supportsCompare && compareTo && { compare_to: compareTo }),
            ...(kpi && targetValue !== null && { target: targetValue }),
          };
    add.mutate({ spec_version: 1, type, title: title.trim(), query, layout: { w: 4, h: 3 } }, { onSuccess: onClose });
  }

  return (
    <form onSubmit={submit} className="space-y-4 text-label text-text-primary">
      <label className="block">
        {s.widgetTitleLabel}
        <input
          ref={titleInput}
          required
          maxLength={200}
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          className={field}
        />
      </label>
      <label className="block">
        {s.widgetTypeLabel}
        <select value={type} onChange={(e) => setType(e.target.value as WidgetSpec['type'])} className={field}>
          {FORM_TYPES.map((value) => (
            <option key={value} value={value}>
              {s.types[value]}
            </option>
          ))}
        </select>
      </label>
      <DatasetSource source={source} onSource={setSource} dataset={dataset} onDataset={setDataset}>
        <label className="block">
          {s.metricLabel}
          <select required value={metric} onChange={(e) => setMetric(e.target.value)} className={field}>
            <option value="">{s.metricPlaceholder}</option>
            {WIDGET_METRICS.map((m) => (
              <option key={m.key} value={m.key}>
                {metricLabel(m.key)}
              </option>
            ))}
          </select>
        </label>
        {dimensions.length > 0 && (
          <label className="block">
            {cs.groupByLabel}
            <select value={groupBy} onChange={(e) => setGroupBy(e.target.value)} className={field}>
              <option value="">{cs.groupByNone}</option>
              {dimensions.map((d) => (
                <option key={d} value={d}>
                  {cs.dimensions[d] ?? d}
                </option>
              ))}
            </select>
          </label>
        )}
        {type === 'kpi' && (
          <>
            {supportsCompare && (
              <>
                <label className="block">
                  {s.compareLabel}
                  <select
                    value={compareTo}
                    onChange={(e) => setCompareTo(e.target.value)}
                    aria-describedby="compare-hint"
                    className={field}
                  >
                    <option value="">{s.compareNone}</option>
                    {Object.entries(s.compareOptions).map(([value, label]) => (
                      <option key={value} value={value}>
                        {label}
                      </option>
                    ))}
                  </select>
                </label>
                <p id="compare-hint" className="text-caption text-text-muted">
                  {s.compareHint}
                </p>
              </>
            )}
            <label className="block">
              {s.targetLabel}
              <input
                inputMode="decimal"
                value={target}
                onChange={(e) => {
                  setTarget(e.target.value);
                  setTargetInvalid(false);
                }}
                aria-invalid={targetInvalid || undefined}
                aria-describedby={targetInvalid ? 'target-error' : undefined}
                className={field}
              />
            </label>
            {targetInvalid && (
              <p id="target-error" role="alert" className="flex items-center gap-1.5 text-caption text-error-fg">
                <CircleAlert className="size-3.5" aria-hidden="true" />
                {s.targetInvalid}
              </p>
            )}
          </>
        )}
      </DatasetSource>
      {add.isError && (
        <p role="alert" className="text-error-fg">
          {s.addFailed}
        </p>
      )}
      <div className={footer}>
        <Button type="button" variant="ghost" onClick={onSwitch}>
          <ArrowLeft aria-hidden="true" className="size-4 text-text-muted" strokeWidth={1.75} />
          {cs.back}
        </Button>
        <div className="flex gap-2">
          <Button type="button" variant="outline" onClick={onClose}>
            {s.cancel}
          </Button>
          <Button type="submit" disabled={add.isPending}>
            {s.addWidget}
          </Button>
        </div>
      </div>
    </form>
  );
}
