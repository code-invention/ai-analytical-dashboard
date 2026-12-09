import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Info, FileX } from 'lucide-react';
import { PageHeader } from '@/components/shell/PageHeader';
import { Alert } from '@/components/ui/alert';
import { Dialog } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { SkeletonText } from '@/components/ui/skeleton';
import { ToastProvider, useToast } from '@/components/ui/toast';
import { parsePageId, useExcludedPages, useExcludePage, useRemovePage } from './api';
import { excludedStrings as s } from './strings';

const dateFormat = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Europe/Berlin' });

function Screen({ tenantId }: { tenantId: string }) {
  const toast = useToast();
  const list = useExcludedPages(tenantId);
  const exclude = useExcludePage(tenantId);
  const remove = useRemovePage(tenantId);
  const [value, setValue] = useState('');
  const [invalid, setInvalid] = useState(false);
  const [confirmId, setConfirmId] = useState<string | null>(null);
  const [removeError, setRemoveError] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const focusInput = useRef(false);

  // The removed row takes its Remove button with it: the field is the next stable control.
  useEffect(() => {
    if (!focusInput.current || confirmId) return;
    focusInput.current = false;
    input.current?.focus();
  });

  const closeConfirm = () => {
    if (remove.isPending) return;
    setConfirmId(null);
    setRemoveError(false);
  };
  const confirmRemove = (pageId: string) =>
    remove.mutate(pageId, {
      onSuccess: () => {
        focusInput.current = true;
        setConfirmId(null);
        toast.success(s.removed);
      },
      onError: () => setRemoveError(true),
    });

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const pageId = parsePageId(value);
    setInvalid(!pageId);
    if (!pageId) return;
    exclude.mutate(pageId, {
      onSuccess: ({ already }) => {
        setValue('');
        if (already) toast.success(s.alreadyListed);
        else toast.success(s.added);
      },
      onError: () => toast.error(s.addFailed),
    });
  };
  const pages = list.data ?? [];

  return (
    <>
      <PageHeader title={s.title} meta={list.isSuccess ? s.meta(pages.length) : undefined} />
      <Alert className="mb-6" icon={<Info className="size-5" />} title={s.noticeTitle}>
        {s.noticeBody}
      </Alert>
      <form onSubmit={submit} noValidate className="mb-6 rounded-lg border border-border-default bg-bg-surface p-4 shadow-sm">
        <label htmlFor="excluded-page-input" className="text-label text-text-primary">
          {s.addLabel}
        </label>
        <div className="mt-2 flex items-start gap-2">
          <input
            id="excluded-page-input"
            ref={input}
            value={value}
            onChange={(e) => {
              setValue(e.target.value);
              setInvalid(false);
            }}
            aria-invalid={invalid}
            aria-describedby="excluded-page-hint"
            autoComplete="off"
            className="h-9 min-w-0 flex-1 rounded-md border border-border-default bg-bg-surface px-3 text-body text-text-primary aria-[invalid=true]:border-error-border"
          />
          <Button type="submit" loading={exclude.isPending}>
            {s.add}
          </Button>
        </div>
        <p id="excluded-page-hint" className={`mt-2 text-caption ${invalid ? 'text-error-fg' : 'text-text-muted'}`}>
          {invalid ? s.invalid : s.addHint}
        </p>
      </form>
      {list.isPending && (
        // SkeletonText carries aria-busy and the hidden "Loading…" text, so the region adds no second label.
        <div role="status">
          <SkeletonText lines={4} />
        </div>
      )}
      {list.isError && (
        <ErrorState
          title={s.loadFailedTitle}
          description={s.loadFailedBody}
          retryLabel={s.retry}
          onRetry={() => void list.refetch()}
        />
      )}
      {list.isSuccess && pages.length === 0 && (
        <EmptyState headingLevel={2} icon={<FileX className="size-5" />} title={s.emptyTitle} description={s.emptyBody} />
      )}
      {list.isSuccess && pages.length > 0 && (
        <div className="overflow-hidden rounded-lg border border-border-default bg-bg-surface shadow-sm">
          <table className="w-full text-left text-body">
            <caption className="sr-only">{s.tableCaption}</caption>
            <thead>
              <tr className="bg-bg-subtle">
                {[s.columnPage, s.columnAdded].map((c) => (
                  <th key={c} scope="col" className="px-4 py-2 font-mono text-caption font-medium uppercase text-text-secondary">
                    {c}
                  </th>
                ))}
                <th scope="col" className="px-4 py-2 text-right font-mono text-caption font-medium uppercase text-text-secondary">
                  {s.columnActions}
                </th>
              </tr>
            </thead>
            <tbody>
              {pages.map((p) => (
                <tr key={p.pageId} className="border-t border-border-default">
                  <td className="px-4 py-3 font-mono text-text-primary">{p.pageId}</td>
                  <td className="px-4 py-3 text-text-secondary">{dateFormat.format(new Date(p.addedAt))}</td>
                  <td className="px-4 py-2 text-right">
                    <Button
                      variant="secondary"
                      size="sm"
                      aria-label={s.removeLabel(p.pageId)}
                      onClick={() => setConfirmId(p.pageId)}
                    >
                      {s.remove}
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {confirmId && (
        <Dialog
          open
          title={s.confirmTitle}
          onRequestClose={closeConfirm}
          footer={
            <>
              <Button variant="secondary" aria-disabled={remove.isPending || undefined} onClick={closeConfirm}>
                {s.cancel}
              </Button>
              <Button variant="danger" loading={remove.isPending} onClick={() => confirmRemove(confirmId)}>
                {s.remove}
              </Button>
            </>
          }
        >
          <p>{s.confirmBody(confirmId)}</p>
          {removeError && (
            <p role="alert" className="mt-2 text-caption text-error-fg">
              {s.removeFailed}
            </p>
          )}
        </Dialog>
      )}
    </>
  );
}

export function ExcludedPages({ tenantId }: { tenantId: string }) {
  return (
    <ToastProvider>
      <Screen tenantId={tenantId} />
    </ToastProvider>
  );
}
