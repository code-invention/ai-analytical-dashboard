import { useState, type FormEvent } from 'react';
import { Button } from '@/components/ui/button';
import { useMetrics } from '@/features/metrics/api';
import type { WidgetSpec } from '@/generated/widget-spec';
import { dashboardStrings as s, metricLabel } from '@/strings';
import { DatasetSource, type WidgetSource } from '@/features/uploads/DatasetSource';
import { useAddWidget } from './api';
import { Dialog } from './Dialog';

const field = 'mt-1 block h-9 w-full rounded-md border border-border-control bg-bg-surface px-3';

export function AddWidgetDialog({ dashboardId, onClose }: { dashboardId: string; onClose: () => void }) {
  const metrics = useMetrics();
  const add = useAddWidget(dashboardId);
  const [title, setTitle] = useState('');
  const [type, setType] = useState<WidgetSpec['type']>('kpi');
  const [metric, setMetric] = useState('');
  const [source, setSource] = useState<WidgetSource>('metric');
  const [dataset, setDataset] = useState('');
  // Only approved metrics can feed a widget.
  const approved = (metrics.data ?? []).filter((m) => m.definition_status === 'approved');

  function submit(event: FormEvent) {
    event.preventDefault();
    add.mutate({ spec_version: 1, type, title: title.trim(), query: source === 'dataset' ? { dataset } : { metric }, layout: { w: 4, h: 3 } }, { onSuccess: onClose });
  }

  return (
    <Dialog title={s.addWidgetTitle} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <label className="block">
          {s.widgetTitleLabel}
          <input required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} className={field} />
        </label>
        <label className="block">
          {s.widgetTypeLabel}
          <select value={type} onChange={(e) => setType(e.target.value as WidgetSpec['type'])} className={field}>
            {Object.entries(s.types).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <DatasetSource source={source} onSource={setSource} dataset={dataset} onDataset={setDataset}>
          <label className="block">
            {s.metricLabel}
            <select required value={metric} onChange={(e) => setMetric(e.target.value)} className={field}>
              <option value="">{s.metricPlaceholder}</option>
              {approved.map((m) => (
                <option key={m.key} value={m.key}>
                  {metricLabel(m.key)}
                </option>
              ))}
            </select>
          </label>
          {metrics.isError && <p role="alert">{s.metricsFailed}</p>}
          {metrics.isSuccess && approved.length === 0 && <p>{s.noMetrics}</p>}
        </DatasetSource>
        {add.isError && (
          <p role="alert" className="text-error-fg">
            {s.addFailed}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="outline" onClick={onClose}>
            {s.cancel}
          </Button>
          <Button type="submit" disabled={add.isPending}>
            {s.addWidget}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
