import type { ReactNode } from 'react';
import { ApiError, useDatasets } from './api';
import { uploadStrings as s } from './strings';

export type WidgetSource = 'metric' | 'dataset';

const field = 'mt-1 block h-9 w-full rounded-md border border-border-control bg-bg-surface px-3';

// The source choice of the add-widget dialog (REQ-049). The metric field stays the caller's: it is the children.
export function DatasetSource({
  source,
  onSource,
  dataset,
  onDataset,
  children,
}: {
  source: WidgetSource;
  onSource: (source: WidgetSource) => void;
  dataset: string;
  onDataset: (id: string) => void;
  children: ReactNode;
}) {
  const datasets = useDatasets(source === 'dataset');
  // An API without the dataset list answers 404: the same hint as an empty list, not a crash.
  const notFound = datasets.error instanceof ApiError && datasets.error.status === 404;
  return (
    <>
      <fieldset className="flex gap-6">
        <legend className="mb-1">{s.sourceLegend}</legend>
        {(['metric', 'dataset'] as const).map((value) => (
          <label key={value} className="flex items-center gap-2">
            <input type="radio" name="widget-source" checked={source === value} onChange={() => onSource(value)} />
            {value === 'metric' ? s.sourceMetric : s.sourceDataset}
          </label>
        ))}
      </fieldset>
      {source === 'metric' && children}
      {source === 'dataset' && (
        <>
          <label className="block">
            {s.datasetLabel}
            <select required value={dataset} onChange={(e) => onDataset(e.target.value)} className={field}>
              <option value="">{s.datasetPlaceholder}</option>
              {(datasets.data ?? []).map((d) => (
                <option key={d.id} value={d.id}>
                  {s.datasetOption(d.name, d.rowCount)}
                </option>
              ))}
            </select>
          </label>
          {datasets.isPending && <p role="status">{s.datasetsLoading}</p>}
          {datasets.isError && !notFound && <p role="alert">{s.datasetsFailed}</p>}
          {((datasets.isSuccess && datasets.data.length === 0) || notFound) && <p>{s.noDatasets}</p>}
        </>
      )}
    </>
  );
}
