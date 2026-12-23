import { useState, type FormEvent, type ReactNode } from 'react';
import { Copy, LayoutGrid } from 'lucide-react';
import { useNavigate } from '@tanstack/react-router';
import { useFreshness } from '@/api/freshness';
import { Button } from '@/components/ui/button';
import { IconTile } from '@/components/ui/icon-tile';
import { SourceLogo } from '@/features/data-sources/SourceLogo';
import { dashboardStrings as s } from '@/strings';
import { useDashboards, useStartDashboard } from './api';
import { availableCatalog, CATALOG_SOURCES, logoSource } from './catalog';
import { Dialog, dialogFooter } from './Dialog';
import { catalogStrings as cs, listStrings as l } from './strings';

type Start = 'copy' | 'widgets';

// A new dashboard never starts as an empty form (Tech Lead, 2026-12-15): it starts as a copy of
// the Management Overview or with ready widgets, so it shows live data at once.
export function NewDashboardDialog({ onClose }: { onClose: () => void }) {
  const start = useStartDashboard();
  const navigate = useNavigate();
  const list = useDashboards();
  const freshness = useFreshness();
  // The system dashboard, found by flag and title as on the overview page.
  const overview = list.data?.find((d) => d.prebuilt && d.title === s.overviewTitle);
  const items = availableCatalog(freshness);
  const [title, setTitle] = useState('');
  const [missing, setMissing] = useState(false);
  const [choice, setChoice] = useState<Start | null>(null);
  const [picked, setPicked] = useState<string[]>([]);
  const mode: Start = choice ?? (overview ? 'copy' : 'widgets');
  const error = missing ? l.titleRequired : start.isError ? l.createFailed : null;

  function submit(event: FormEvent) {
    event.preventDefault();
    const trimmed = title.trim();
    setMissing(!trimmed);
    if (!trimmed) return;
    start.mutate(
      {
        title: trimmed,
        start:
          mode === 'copy' && overview
            ? { kind: 'copy', sourceId: overview.id }
            : { kind: 'widgets', specs: items.filter((i) => picked.includes(i.id)).map((i) => i.spec) },
      },
      { onSuccess: (d) => navigate({ to: '/dashboards/$id', params: { id: d.id } }) },
    );
  }

  const toggle = (id: string) => setPicked((now) => (now.includes(id) ? now.filter((p) => p !== id) : [...now, id]));
  // A choice is a card: the whole card selects it, and the selected card carries the brand colour.
  const option = (value: Start, label: string, hint: string, icon: ReactNode) => (
    <div
      className={`relative flex items-start gap-3 rounded-lg border p-3 transition-colors ${
        mode === value ? 'border-action-primary bg-bg-brand-subtle' : 'border-border-default hover:border-border-strong hover:bg-bg-subtle'
      }`}
    >
      <IconTile tone={mode === value ? 'solid' : 'neutral'} size="md">
        {icon}
      </IconTile>
      <div className="min-w-0 flex-1">
        <label htmlFor={`dashboard-start-${value}`} className="block text-label text-text-primary after:absolute after:inset-0">
          {label}
        </label>
        <p id={`dashboard-start-${value}-hint`} className="text-caption text-text-secondary">
          {hint}
        </p>
      </div>
      <input
        type="radio"
        id={`dashboard-start-${value}`}
        name="dashboard-start"
        checked={mode === value}
        aria-describedby={`dashboard-start-${value}-hint`}
        onChange={() => setChoice(value)}
        // Above the layer of the label that covers the card, so a click lands on the radio itself.
        className="relative z-10 mt-1 accent-action-primary"
      />
    </div>
  );

  return (
    <Dialog title={l.dialogTitle} onClose={onClose} size="lg">
      <form onSubmit={submit} noValidate className="space-y-5">
        <div>
          <label htmlFor="dashboard-title" className="text-label text-text-primary">
            {l.titleLabel}
          </label>
          <input
            id="dashboard-title"
            required
            maxLength={200}
            value={title}
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? 'dashboard-title-error' : undefined}
            onChange={(e) => {
              setTitle(e.target.value);
              setMissing(false);
            }}
            className={`mt-1 block h-9 w-full rounded-md border bg-bg-surface px-3 text-body shadow-xs ${
              error ? 'border-error' : 'border-border-control hover:border-border-strong'
            }`}
          />
          {error && (
            <p id="dashboard-title-error" role="alert" className="mt-1 text-caption text-error-fg">
              {error}
            </p>
          )}
        </div>
        <fieldset>
          <legend className="text-label text-text-primary">{l.startLegend}</legend>
          <div className="mt-2 space-y-2">
            {overview && option('copy', l.startCopy, l.startCopyHint, <Copy strokeWidth={1.75} />)}
            {option('widgets', l.startWidgets, l.startWidgetsHint, <LayoutGrid strokeWidth={1.75} />)}
            {mode === 'widgets' && (
              <div className="space-y-3 rounded-lg border border-border-default bg-bg-subtle p-3">
                {CATALOG_SOURCES.map((source) => {
                  const group = items.filter((i) => i.source === source);
                  if (group.length === 0) return null;
                  return (
                    <fieldset key={source}>
                      <legend className="flex items-center gap-2 font-mono text-overline uppercase text-text-muted">
                        <SourceLogo source={logoSource(source)} size="sm" />
                        {cs.sources[source]}
                      </legend>
                      <div className="mt-1.5 grid gap-1.5 sm:grid-cols-2">
                        {group.map((item) => (
                          <label
                            key={item.id}
                            className="flex cursor-pointer items-center gap-2 rounded-md border border-border-default bg-bg-surface px-2.5 py-2 text-label font-normal text-text-primary shadow-xs hover:border-border-strong has-checked:border-action-primary"
                          >
                            <input
                              type="checkbox"
                              checked={picked.includes(item.id)}
                              onChange={() => toggle(item.id)}
                              className="accent-action-primary"
                            />
                            <span className="min-w-0 flex-1 truncate">{item.spec.title}</span>
                            <span className="shrink-0 text-caption text-text-muted">{s.types[item.spec.type]}</span>
                          </label>
                        ))}
                      </div>
                    </fieldset>
                  );
                })}
              </div>
            )}
          </div>
        </fieldset>
        <div className={dialogFooter}>
          <Button type="button" variant="secondary" onClick={onClose}>
            {s.cancel}
          </Button>
          <Button type="submit" loading={start.isPending}>
            {s.create}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
