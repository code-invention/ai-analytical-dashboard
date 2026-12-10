import { useRef, useState, type FormEvent, type RefObject } from 'react';
import { Upload as UploadIcon } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { UploadError, useUploadFile, type Upload } from './api';
import { MAX_FILE_BYTES } from './confirm';
import { uploadStrings as s } from './strings';

// REQ-046: the same limit as the API; the browser check saves the upload.
export function fileProblem(file: File): string | null {
  if (!/\.(csv|xlsx)$/i.test(file.name)) return s.wrongType;
  return file.size > MAX_FILE_BYTES ? s.tooLarge : null;
}

function serverProblem(error: unknown): string {
  if (error instanceof UploadError) {
    if (error.status === 413) return s.tooLarge;
    if (error.status === 415) return s.wrongType;
    if (error.status === 422) return s.uploadRejected;
  }
  return s.uploadFailed;
}

export function UploadStep({
  headingRef,
  onUploaded,
}: {
  headingRef: RefObject<HTMLHeadingElement | null>;
  onUploaded: (upload: Upload) => void;
}) {
  const upload = useUploadFile();
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [problem, setProblem] = useState<string | null>(null);

  function choose(chosen: File | null) {
    setFile(chosen);
    setProblem(chosen ? fileProblem(chosen) : null);
    upload.reset();
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const found = file ? fileProblem(file) : s.noFile;
    if (found || !file) {
      setProblem(found);
      input.current?.focus();
      return;
    }
    upload.mutate(file, {
      onSuccess: onUploaded,
      onError: (error) => {
        setProblem(serverProblem(error));
        input.current?.focus();
      },
    });
  }

  return (
    <section aria-labelledby="upload-heading">
      <h2 id="upload-heading" ref={headingRef} tabIndex={-1} className="mb-4 text-heading-2">
        {s.uploadHeading}
      </h2>
      <form onSubmit={submit} noValidate className="space-y-4">
        <div className="flex items-start gap-4 rounded-xl border border-dashed border-border-control bg-bg-brand-subtle p-4">
          <span aria-hidden="true" className="flex size-10 items-center justify-center rounded-lg bg-bg-surface text-text-link">
            <UploadIcon className="size-5" />
          </span>
          <div className="min-w-0 flex-1">
            <label htmlFor="upload-file" className="block text-label">
              {s.fileLabel}
            </label>
            <input
              id="upload-file"
              ref={input}
              type="file"
              accept=".csv,.xlsx"
              aria-invalid={problem ? true : undefined}
              aria-describedby={problem ? 'upload-hint upload-error' : 'upload-hint'}
              onChange={(e) => choose(e.target.files?.[0] ?? null)}
              className="mt-2 block w-full text-body"
            />
            <p id="upload-hint" className="mt-2 text-caption text-text-secondary">
              {s.fileHint}
            </p>
            {problem && (
              <p id="upload-error" role="alert" className="mt-2 flex items-center gap-1.5 text-caption text-error-fg">
                <span aria-hidden="true">&#9888;</span>
                {problem}
              </p>
            )}
          </div>
        </div>
        <Button type="submit" disabled={upload.isPending}>
          {s.upload}
        </Button>
        <p role="status" className="text-body text-text-secondary">
          {upload.isPending && file ? s.uploading(file.name) : ''}
        </p>
      </form>
    </section>
  );
}
