import { useRef, useState, type DragEvent, type FormEvent, type RefObject } from 'react';
import { CircleAlert, FileSpreadsheet, FolderOpen, Upload as UploadIcon, X } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';
import { UploadError, useUploadFile, type Upload } from './api';
import { MAX_FILE_BYTES } from './confirm';
import { uploadStrings as s } from './strings';

// REQ-046: the same limit as the API; the browser check saves the upload.
export function fileProblem(file: File): string | null {
  if (!/\.(csv|xlsx)$/i.test(file.name)) return s.wrongType;
  return file.size > MAX_FILE_BYTES ? s.tooLarge : null;
}

export function fileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  return kb < 1024 ? `${kb.toFixed(1)} KB` : `${(kb / 1024).toFixed(1)} MB`;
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
  const [dragging, setDragging] = useState(false);

  function choose(chosen: File | null) {
    // A new choice during the upload would leave a stored file that the page does not know.
    if (upload.isPending) return;
    setFile(chosen);
    setProblem(chosen ? fileProblem(chosen) : null);
    upload.reset();
  }

  function remove() {
    // An empty value lets the user choose the same file again.
    if (input.current) input.current.value = '';
    choose(null);
    input.current?.focus();
  }

  function drop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    const dropped = event.dataTransfer.files[0];
    if (!dropped) return;
    if (input.current) input.current.value = '';
    choose(dropped);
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
      <h3 id="upload-heading" ref={headingRef} tabIndex={-1} className="mb-3 text-label text-text-primary">
        {s.uploadHeading}
      </h3>
      <form onSubmit={submit} noValidate className="space-y-4">
        <div
          data-dragging={dragging || undefined}
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={(event) => {
            // The event also fires when the pointer moves onto a child of the zone.
            if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false);
          }}
          onDrop={drop}
          className={cn(
            'relative flex flex-col items-center gap-3 rounded-lg border border-dashed px-6 py-8 text-center transition-colors',
            dragging ? 'border-action-primary bg-bg-brand-subtle' : problem ? 'border-error bg-bg-subtle' : 'border-border-strong bg-bg-subtle',
          )}
        >
          <span aria-hidden="true" className="flex size-10 items-center justify-center rounded-md border border-border-default bg-bg-surface text-text-link">
            <UploadIcon className="size-5" />
          </span>
          <div>
            <p className="text-label text-text-primary">{s.dropHere}</p>
            <p id="upload-hint" className="mt-1 text-caption text-text-secondary">
              {s.fileHint}
            </p>
          </div>
          <div>
            {/* The native input stays the real control: the keyboard and a screen reader use it. The label is its visible button. */}
            <input
              id="upload-file"
              ref={input}
              type="file"
              accept=".csv,.xlsx"
              aria-invalid={problem ? true : undefined}
              aria-describedby={problem ? 'upload-hint upload-error' : 'upload-hint'}
              onChange={(event) => choose(event.target.files?.[0] ?? null)}
              className="peer sr-only"
            />
            <label
              htmlFor="upload-file"
              className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-md border border-border-default bg-bg-surface px-3.5 text-body font-medium text-text-primary shadow-xs transition-colors hover:border-border-strong hover:bg-bg-subtle peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-focus-ring"
            >
              <FolderOpen aria-hidden="true" className="size-4" />
              {s.browse}
            </label>
          </div>
        </div>
        {file && (
          <div className="flex items-center gap-3 rounded-lg border border-border-default bg-bg-surface p-3">
            <span aria-hidden="true" className="flex size-9 shrink-0 items-center justify-center rounded-md bg-bg-brand-subtle text-text-link">
              <FileSpreadsheet className="size-4.5" />
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-label text-text-primary">{file.name}</p>
              <p className="text-caption text-text-secondary">{fileSize(file.size)}</p>
            </div>
            <Button type="button" variant="ghost" size="sm" aria-label={s.removeFile(file.name)} disabled={upload.isPending} onClick={remove}>
              <X aria-hidden="true" className="size-4" />
            </Button>
          </div>
        )}
        {problem && (
          <p id="upload-error" role="alert" className="flex items-center gap-1.5 text-caption text-error-fg">
            <CircleAlert aria-hidden="true" className="size-3.5 shrink-0" />
            {problem}
          </p>
        )}
        <Button type="submit" loading={upload.isPending}>
          <UploadIcon aria-hidden="true" className="size-4" />
          {s.upload}
        </Button>
        <p role="status" className="text-body text-text-secondary">
          {upload.isPending && file ? s.uploading(file.name) : ''}
        </p>
      </form>
    </section>
  );
}
