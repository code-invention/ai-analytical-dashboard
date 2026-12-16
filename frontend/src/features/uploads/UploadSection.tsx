import { useEffect, useRef, useState } from 'react';
import { Link } from '@tanstack/react-router';
import { FileSpreadsheet, Upload as UploadIcon } from 'lucide-react';
import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Card, CardHeader } from '@/components/ui/card';
import { EmptyState } from '@/components/ui/empty-state';
import { Skeleton } from '@/components/ui/skeleton';
import { Stepper } from '@/components/ui/stepper';
import { cn } from '@/lib/utils';
import { useDatasets, type MappingConfirmed } from './api';
import { MappingStep } from './MappingStep';
import { uploadStrings as s } from './strings';
import { UploadStep } from './UploadStep';

// Step 0 is the closed state: the list of the datasets.
type Phase = { step: 0 } | { step: 1 } | { step: 2; uploadId: string } | { step: 3; result: MappingConfirmed; names: Map<number, string> };

const berlin = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/Berlin' });
const th = 'px-4 py-2 text-overline uppercase text-text-muted';

function DatasetList() {
  const datasets = useDatasets();
  if (datasets.isPending) {
    return (
      <div role="status" className="flex flex-col gap-3">
        <span className="sr-only">{s.datasetsLoading}</span>
        <Skeleton className="h-6 w-full" />
        <Skeleton className="h-6 w-full" />
      </div>
    );
  }
  if (datasets.isError) {
    return (
      <Alert
        status="error"
        title={s.datasetsFailed}
        action={
          <Button variant="secondary" size="sm" onClick={() => void datasets.refetch()}>
            {s.retry}
          </Button>
        }
      />
    );
  }
  if (datasets.data.length === 0) {
    return <EmptyState compact icon={<FileSpreadsheet className="size-5" />} title={s.noFilesTitle} description={s.noFilesBody} />;
  }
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
          {datasets.data.map((d) => (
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

// The upload lives on the Data sources page (Tech Lead, 2026-12-15): the card lists the datasets and opens the three steps in place.
export function UploadSection({ className }: { className?: string }) {
  const [phase, setPhase] = useState<Phase>({ step: 0 });
  const heading = useRef<HTMLHeadingElement>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const shown = useRef(phase.step);

  // After a step change the focus goes to the heading of the new step (REQ-076); after a close it goes back to the button.
  useEffect(() => {
    if (shown.current === phase.step) return;
    shown.current = phase.step;
    (phase.step === 0 ? opener.current : heading.current)?.focus();
  }, [phase.step]);

  return (
    <Card className={className}>
      <CardHeader
        headingLevel={2}
        title={s.sectionTitle}
        meta={s.sectionMeta}
        actions={
          // The keys make two buttons: one reused button would fade from the grey style to the blue style, with low contrast on the way.
          phase.step === 0 ? (
            <Button key="open" ref={opener} size="sm" onClick={() => setPhase({ step: 1 })}>
              <UploadIcon aria-hidden="true" className="size-4" />
              {s.startUpload}
            </Button>
          ) : (
            <Button key="close" variant="secondary" size="sm" onClick={() => setPhase({ step: 0 })}>
              {phase.step === 3 ? s.close : s.cancel}
            </Button>
          )
        }
      />
      {phase.step === 0 && (
        <div className="space-y-4">
          <p className="max-w-3xl text-body text-text-secondary">{s.sectionIntro}</p>
          <DatasetList />
        </div>
      )}
      {phase.step > 0 && <Stepper steps={s.steps} current={phase.step} className="mb-5" />}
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
    </Card>
  );
}
