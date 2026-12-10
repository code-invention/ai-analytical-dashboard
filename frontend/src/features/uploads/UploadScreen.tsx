import { useEffect, useRef, useState } from 'react';
import { Link } from '@tanstack/react-router';
import { PageHeader } from '@/components/shell/PageHeader';
import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Stepper } from '@/components/ui/stepper';
import type { MappingConfirmed } from './api';
import { MappingStep } from './MappingStep';
import { uploadStrings as s } from './strings';
import { UploadStep } from './UploadStep';

type Phase = { step: 1 } | { step: 2; uploadId: string } | { step: 3; result: MappingConfirmed; names: Map<number, string> };

export function UploadScreen() {
  const [phase, setPhase] = useState<Phase>({ step: 1 });
  const heading = useRef<HTMLHeadingElement>(null);
  const first = useRef(true);

  // After a step change the focus goes to the heading of the new step (REQ-076).
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    heading.current?.focus();
  }, [phase.step]);

  return (
    <>
      <PageHeader title={s.title} meta={s.meta} />
      <Stepper steps={s.steps} current={phase.step} className="mb-6" />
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
          <h2 id="done-heading" ref={heading} tabIndex={-1} className="text-heading-2">
            {s.doneHeading}
          </h2>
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
    </>
  );
}
