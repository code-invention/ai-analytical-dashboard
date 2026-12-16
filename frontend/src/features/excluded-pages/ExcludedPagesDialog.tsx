import { useEffect, useRef, useState, type FormEvent } from 'react';
import { ArrowUpRight } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Dialog } from '@/components/ui/dialog';
import { ConfirmPanel } from '@/features/data-sources/StepParts';
import { parsePageId, useExcludedPages, useExcludePage, useRemovePage } from './api';
import { excludedStrings as s } from './strings';

const dateFormat = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Europe/Berlin' });
// Table header cell: the Artifact table pattern (mono overline token, muted text).
const TH = 'h-9.5 px-3 font-mono text-overline uppercase text-text-muted';
// Notion shows the page only to a reader who has access to it. AIAD reads nothing from the page (REQ-077).
const notionUrl = (pageId: string) => `https://www.notion.so/${pageId}`;

// A row has no title to show, so its number in the list names it.
interface Row {
  pageId: string;
  number: number;
}

// The TeamOS pages that stay out of AIAD (REQ-057). The TeamOS card of the Data sources page opens it.
export function ExcludedPagesDialog({ tenantId, onClose }: { tenantId: string; onClose: () => void }) {
  const list = useExcludedPages(tenantId);
  const exclude = useExcludePage(tenantId);
  const remove = useRemovePage(tenantId);
  const [value, setValue] = useState('');
  const [invalid, setInvalid] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string }>();
  // The row whose removal waits for a confirmation. The confirmation shows in place of the list.
  const [confirm, setConfirm] = useState<Row | null>(null);
  const [removeFailed, setRemoveFailed] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const rowButtons = useRef(new Map<string, HTMLButtonElement>());
  // Where the focus goes when the confirmation closes: the Remove button of the row, or the field when the row is gone (REQ-076).
  const back = useRef<'row' | 'field'>('row');
  const was = useRef<Row | null>(null);
  useEffect(() => {
    if (was.current && !confirm) {
      const opener = rowButtons.current.get(was.current.pageId);
      (back.current === 'row' && opener ? opener : input.current)?.focus();
    }
    was.current = confirm;
  }, [confirm]);
  const busy = exclude.isPending || remove.isPending;
  const pages = list.data ?? [];

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (busy) return;
    const pageId = parsePageId(value);
    setInvalid(!pageId);
    setMessage(undefined);
    if (!pageId) {
      // The error is announced as an alert, and the focus goes to the field that has it (REQ-076).
      input.current?.focus();
      return;
    }
    exclude.mutate(pageId, {
      onSuccess: ({ already }) => {
        setValue('');
        setMessage({ ok: true, text: already ? s.alreadyListed : s.added });
      },
      onError: () => setMessage({ ok: false, text: s.addFailed }),
    });
  };
  const openConfirm = (row: Row) => {
    setMessage(undefined);
    setRemoveFailed(false);
    setConfirm(row);
  };
  const cancel = () => {
    if (remove.isPending) return;
    back.current = 'row';
    setConfirm(null);
  };
  const confirmRemove = (row: Row) =>
    remove.mutate(row.pageId, {
      onSuccess: () => {
        back.current = 'field';
        setConfirm(null);
        setMessage({ ok: true, text: s.removed });
      },
      onError: () => setRemoveFailed(true),
    });

  return (
    <Dialog
      open
      title={s.title}
      onRequestClose={(reason) => {
        if (busy) return;
        // Escape in the confirmation goes back to the list; the X button and Escape in the list close the dialog.
        if (confirm && reason === 'escape') cancel();
        else onClose();
      }}
      footer={
        confirm ? undefined : (
          <Button variant="secondary" disabled={busy} onClick={onClose}>
            {s.close}
          </Button>
        )
      }
    >
      {/* One live region that stays mounted, also in the confirmation: a change of its text is announced. The visible success text is hidden from the accessibility tree, so the sentence is there once. A failure has its own alert role. */}
      <p role="status" className="sr-only">
        {message?.ok ? message.text : ''}
      </p>
      {confirm ? (
        <ConfirmPanel
          title={s.confirmTitle}
          confirmLabel={s.confirmRemove}
          cancelLabel={s.cancel}
          focus="cancel"
          destructive
          busy={remove.isPending}
          error={removeFailed ? s.removeFailed : undefined}
          onConfirm={() => confirmRemove(confirm)}
          onCancel={cancel}
        >
          <p>{s.confirmBody(confirm.number)}</p>
          {/* The row number does not say which page it is: the Admin can look before the page comes back (review of pull request 423). The link takes the colour of the warning text. */}
          <a
            href={notionUrl(confirm.pageId)}
            target="_blank"
            rel="noopener noreferrer"
            aria-label={s.openLabel(confirm.number)}
            className="mt-2 inline-flex min-h-6 items-center gap-1 rounded-xs text-label underline"
          >
            {s.open}
            <ArrowUpRight aria-hidden="true" className="size-4" />
          </a>
        </ConfirmPanel>
      ) : (
        <div className="space-y-4">
          <p className="text-body text-text-secondary">{s.intro}</p>
          <form onSubmit={submit} noValidate>
            <label htmlFor="excluded-page-link" className="text-label text-text-primary">
              {s.addLabel}
            </label>
            <div className="mt-1 flex items-start gap-2">
              <input
                id="excluded-page-link"
                ref={input}
                type="text"
                autoComplete="off"
                spellCheck={false}
                maxLength={2048}
                value={value}
                onChange={(e) => {
                  setValue(e.target.value);
                  setInvalid(false);
                }}
                aria-invalid={invalid ? true : undefined}
                aria-describedby={`excluded-page-hint${invalid ? ' excluded-page-error' : ''}`}
                className={`block h-9 min-w-0 flex-1 rounded-md border bg-bg-surface px-3 text-body ${invalid ? 'border-error' : 'border-border-control hover:border-border-strong'}`}
              />
              <Button type="submit" loading={exclude.isPending}>
                {s.add}
              </Button>
            </div>
            <p id="excluded-page-hint" className="mt-1 text-caption text-text-secondary">
              {s.addHint}
            </p>
            {invalid && (
              <p id="excluded-page-error" role="alert" className="mt-1 text-caption text-error-fg">
                {s.invalid}
              </p>
            )}
          </form>
          {message &&
            (message.ok ? (
              <p aria-hidden="true" className="text-body text-text-primary">
                {message.text}
              </p>
            ) : (
              <p role="alert" className="text-body text-error-fg">
                {message.text}
              </p>
            ))}
          {list.isPending && (
            <p role="status" className="text-body text-text-secondary">
              {s.loading}
            </p>
          )}
          {list.isError && (
            <div className="space-y-2">
              <p role="alert" className="text-body text-error-fg">
                {s.loadFailed}
              </p>
              <Button variant="secondary" size="sm" onClick={() => void list.refetch()}>
                {s.retry}
              </Button>
            </div>
          )}
          {list.isSuccess && pages.length === 0 && <p className="text-body text-text-secondary">{s.empty}</p>}
          {list.isSuccess && pages.length > 0 && (
            <table className="w-full text-left text-body">
              <caption className="sr-only">{s.tableCaption}</caption>
              <thead>
                <tr className="bg-bg-subtle">
                  <th scope="col" className={TH}>
                    {s.columnPage}
                  </th>
                  <th scope="col" className={TH}>
                    {s.columnAdded}
                  </th>
                  <th scope="col" className={`${TH} text-right`}>
                    {s.columnActions}
                  </th>
                </tr>
              </thead>
              <tbody>
                {pages.map((p, index) => {
                  const row = { pageId: p.pageId, number: index + 1 };
                  return (
                    <tr key={p.pageId} className="border-t border-border-subtle">
                      <th scope="row" className="h-11 px-3 font-normal text-text-primary">
                        {s.page(row.number)}
                      </th>
                      <td className="h-11 px-3 text-text-secondary">{dateFormat.format(new Date(p.addedAt))}</td>
                      <td className="px-3 py-2">
                        <div className="flex flex-wrap items-center justify-end gap-x-3 gap-y-1">
                          <a
                            href={notionUrl(p.pageId)}
                            target="_blank"
                            rel="noopener noreferrer"
                            aria-label={s.openLabel(row.number)}
                            className="inline-flex min-h-6 items-center gap-1 rounded-xs text-label text-text-link hover:underline"
                          >
                            {s.open}
                            <ArrowUpRight aria-hidden="true" className="size-4" />
                          </a>
                          <Button
                            ref={(el) => {
                              if (el) rowButtons.current.set(p.pageId, el);
                              else rowButtons.current.delete(p.pageId);
                            }}
                            variant="secondary"
                            size="sm"
                            aria-label={s.removeLabel(row.number)}
                            onClick={() => openConfirm(row)}
                          >
                            {s.remove}
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      )}
    </Dialog>
  );
}
