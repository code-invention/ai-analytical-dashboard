import { useEffect, useRef, useState } from 'react';
import { Link } from '@tanstack/react-router';
import { FileSpreadsheet, Upload as UploadIcon } from 'lucide-react';
import { Alert } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardHeader } from '@/components/ui/card';
import { Dialog } from '@/components/ui/dialog';
import { Skeleton } from '@/components/ui/skeleton';
import { Stepper } from '@/components/ui/stepper';
import { cn } from '@/lib/utils';
import { useDatasets, type Dataset, type MappingConfirmed } from './api';
import { MappingStep } from './MappingStep';
import { uploadStrings as s } from './strings';
import { UploadStep } from './UploadStep';

const berlin = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/Berlin' });
const th = 'px-4 py-2 text-overline uppercase text-text-muted';

// The same tile as a source logo, with a symbol in place of a product mark: the card stands in one grid with the sources.
function FileTile() {
  return (
    <span
      aria-hidden="true"
      className="flex size-10 shrink-0 items-center justify-center rounded-lg border border-border-default bg-bg-surface text-text-secondary shadow-xs"
    >
      <FileSpreadsheet className="size-5" strokeWidth={1.75} />
    </span>
  );
}

function DatasetTable({ datasets }: { datasets: Dataset[] }) {
  return (
    <div className="overflow-hidden rounded-lg border border-border-default">
      <table className="w-full text-left text-body">
        <caption className="sr-only">{s.datasetsTable}</caption>
        <thead className="border-b border-border-default bg-bg-subtle">
          <tr>
            <th scope="col" className={th}>
              {s.colDataset}
            </th>
            <th scope="col" className={cn(th, 'text-right')}>
              {s.colRows}
            </th>
            <th scope="col" className={cn(th, 'text-right')}>
              {s.colColumns}
            </th>
            <th scope="col" className={th}>
              {s.colUploaded}
            </th>
          </tr>
        </thead>
        <tbody>
          {datasets.map((d) => (
            <tr key={d.id} className="border-b border-border-default last:border-b-0">
              <th scope="row" className="px-4 py-3 text-label font-medium text-text-primary">
                <span className="flex items-center gap-2">
                  <FileSpreadsheet aria-hidden="true" className="size-4 shrink-0 text-text-link" />
                  {d.name}
                </span>
              </th>
              <td className="px-4 py-3 text-right tabular-nums">{d.rowCount.toLocaleString('en-US')}</td>
              <td className="px-4 py-3 text-right tabular-nums">{d.columns?.length ?? ''}</td>
              <td className="px-4 py-3 text-text-secondary">{berlin.format(new Date(d.uploadedAt))}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// The list of the datasets. The card shows the figures only: a table would make it taller than the source cards.
function FilesDialog({ datasets, onClose }: { datasets: Dataset[]; onClose: () => void }) {
  return (
    <Dialog
      open
      size="lg"
      icon={<FileTile />}
      title={s.filesTitle}
      onRequestClose={onClose}
      footer={
        <Button variant="secondary" onClick={onClose}>
          {s.close}
        </Button>
      }
    >
      <div className="space-y-4">
        <p className="text-body text-text-secondary">{s.filesIntro}</p>
        <DatasetTable datasets={datasets} />
      </div>
    </Dialog>
  );
}

type Phase = { step: 1 } | { step: 2; uploadId: string } | { step: 3; result: MappingConfirmed; names: Map<number, string> };

// The three steps, in a dialog like the connect flow of a source. The dialog gives the focus back to the card button on close.
function UploadDialog({ onClose }: { onClose: () => void }) {
  const [phase, setPhase] = useState<Phase>({ step: 1 });
  const heading = useRef<HTMLHeadingElement>(null);
  const shown = useRef(phase.step);

  // The heading of the step gets the focus: on open (the dialog's initial focus) and after each step change (REQ-076).
  useEffect(() => {
    if (shown.current === phase.step) return;
    shown.current = phase.step;
    heading.current?.focus();
  }, [phase.step]);

  return (
    <Dialog
      open
      size="xl"
      icon={<FileTile />}
      title={s.uploadTitle}
      onRequestClose={onClose}
      initialFocus={heading}
      footer={
        // The keys make two buttons: one reused button would change its text in place while it keeps the focus.
        phase.step === 3 ? (
          <Button key="close" variant="secondary" onClick={onClose}>
            {s.close}
          </Button>
        ) : (
          <Button key="cancel" variant="secondary" onClick={onClose}>
            {s.cancel}
          </Button>
        )
      }
    >
      <div className="space-y-5">
        <Stepper variant="bar" steps={s.steps} current={phase.step} />
        {phase.step === 1 && <UploadStep headingRef={heading} onUploaded={(u) => setPhase({ step: 2, uploadId: u.id })} />}
        {phase.step === 2 && (
          <MappingStep
            key={phase.uploadId}
            uploadId={phase.uploadId}
            headingRef={heading}
            onBack={() => setPhase({ step: 1 })}
            onDone={(result, rows) => setPhase({ step: 3, result, names: new Map(rows.map((r) => [r.index, r.name])) })}
          />
        )}
        {phase.step === 3 && (
          <section aria-labelledby="done-heading" className="space-y-4">
            <h3 id="done-heading" ref={heading} tabIndex={-1} className="text-label text-text-primary">
              {s.doneHeading}
            </h3>
            <Alert status="success" title={s.doneRows(phase.result.rows)}>
              {s.doneUse}
            </Alert>
            {phase.result.warnings.length > 0 && (
              <Alert status="warning" title={s.keptWarnings}>
                <ul className="list-disc pl-5">
                  {phase.result.warnings.map((w) => (
                    <li key={w.index}>
                      <strong>{phase.names.get(w.index) ?? w.index}</strong>: {w.warning}
                    </li>
                  ))}
                </ul>
              </Alert>
            )}
            {!phase.result.fileDeleted && <p className="text-body text-text-secondary">{s.doneFileKept}</p>}
            <div className="flex gap-3">
              <Button asChild>
                <Link to="/dashboards">{s.toDashboards}</Link>
              </Button>
              <Button variant="secondary" onClick={() => setPhase({ step: 1 })}>
                {s.uploadAnother}
              </Button>
            </div>
          </section>
        )}
      </div>
    </Dialog>
  );
}

// The upload lives on the Data sources page (Tech Lead, 2026-12-15), as one card in the grid of the sources:
// the figures of the datasets, a button to the list, and the three steps in a dialog.
export function UploadCard() {
  const datasets = useDatasets();
  const [uploading, setUploading] = useState(false);
  const [listing, setListing] = useState(false);
  const files = datasets.data ?? [];
  const rows = files.reduce((sum, d) => sum + d.rowCount, 0);
  const last = files.reduce<string | undefined>((latest, d) => (!latest || d.uploadedAt > latest ? d.uploadedAt : latest), undefined);
  const figures = [
    { key: 'datasets', value: files.length.toLocaleString('en-US'), label: s.figureDatasets(files.length) },
    { key: 'rows', value: rows.toLocaleString('en-US'), label: s.figureRows(rows) },
  ];

  return (
    <Card className="flex flex-col">
      <CardHeader
        headingLevel={2}
        title={s.sectionTitle}
        meta={s.sectionMeta}
        media={<FileTile />}
        // Dot and word, like the status of a source (REQ-076).
        actions={datasets.isSuccess && <Badge status={files.length > 0 ? 'success' : 'neutral'}>{s.fileCount(files.length)}</Badge>}
      />
      <div className="space-y-4">
        {datasets.isPending && (
          <div role="status" className="flex flex-col gap-3">
            <span className="sr-only">{s.datasetsLoading}</span>
            <Skeleton className="h-6 w-2/3" />
            <Skeleton className="h-6 w-1/2" />
          </div>
        )}
        {datasets.isError && (
          <Alert
            status="error"
            title={s.datasetsFailed}
            action={
              <Button variant="secondary" size="sm" onClick={() => void datasets.refetch()}>
                {s.retry}
              </Button>
            }
          />
        )}
        {datasets.isSuccess && files.length === 0 && <p className="text-body text-text-secondary">{s.sectionIntro}</p>}
        {datasets.isSuccess && files.length > 0 && (
          <>
            <dl className="flex flex-wrap gap-x-8 gap-y-3">
              {figures.map((figure) => (
                <div key={figure.key} className="flex flex-col-reverse">
                  <dt className="text-caption text-text-muted first-letter:uppercase">{figure.label}</dt>
                  <dd className="text-metric-sm tabular-nums text-text-primary">{figure.value}</dd>
                </div>
              ))}
            </dl>
            <div className="flex flex-wrap items-center gap-2">
              <Button variant="ghost" size="sm" className="-ml-2.5" onClick={() => setListing(true)}>
                {s.viewFiles(files.length)}
              </Button>
            </div>
          </>
        )}
      </div>
      <div className="mt-auto pt-4">
        <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-2 border-t border-border-subtle pt-4">
          {last && <p className="text-caption text-text-secondary">{s.lastUpload(berlin.format(new Date(last)))}</p>}
          <Button size="sm" className="ml-auto" onClick={() => setUploading(true)}>
            <UploadIcon aria-hidden="true" className="size-4" />
            {s.startUpload}
          </Button>
        </div>
      </div>
      {uploading && <UploadDialog onClose={() => setUploading(false)} />}
      {listing && <FilesDialog datasets={files} onClose={() => setListing(false)} />}
    </Card>
  );
}
