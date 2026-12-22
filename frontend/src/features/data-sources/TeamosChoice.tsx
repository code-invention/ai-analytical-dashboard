import { useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ApiError, apiJson } from '@/api/client';
import { useConnectors } from './api';
import { Button } from '@/components/ui/button';
import { connectStrings as c } from './connect-strings';
import { ConfirmPanel, Footer, RemovalWarning, useMounted, useGuard, useRefocus, useSave, type StepProps } from './StepParts';
import { resolveLink, type DatabaseList } from './sync';
import { dataSourcesStrings as s } from './strings';
import { syncStrings as t } from './sync-strings';

type Pending = null | 'checking' | 'link' | 'removal';

// The access test reads each database, so the server takes 20 at most.
const MAX_DATABASES = 20;

// Step 3 for Notion: the projects databases from a list, or one more from a pasted Notion link (REQ-091).
export function TeamosChoice(props: StepProps) {
  const { tenantId, guardRef, footerEl, headingRef, onClose } = props;
  const list = useQuery({
    queryKey: ['admin', 'source-lists', tenantId, 'teamos'],
    queryFn: () => apiJson<DatabaseList>('/api/admin/connectors/teamos/databases'),
    retry: false,
    gcTime: 0,
  });
  const root = useRef<HTMLDivElement>(null);
  const [changed, setChanged] = useState<Set<string>>();
  const [query, setQuery] = useState('');
  const [link, setLink] = useState('');
  const [linkError, setLinkError] = useState<string>();
  const [choiceError, setChoiceError] = useState<string>();
  const [found, setFound] = useState<{ id: string; title: string }>();
  const [pending, setPending] = useState<Pending>(null);
  const { saving, error, setError, save } = useSave(props);
  const mounted = useMounted();

  useRefocus(pending === 'link' || pending === 'removal', root, headingRef);
  useGuard(guardRef, pending === 'checking' || saving, pending && pending !== 'checking' && !saving ? () => setPending(null) : undefined);

  const databases = list.data?.databases ?? [];
  const shown = databases.filter((d) => d.title.toLowerCase().includes(query.trim().toLowerCase()));
  const filters = useConnectors(tenantId).data?.find((c) => c.source === 'teamos')?.filters;
  const savedFirst = typeof filters?.projectsDatabaseId === 'string' ? filters.projectsDatabaseId : undefined;
  const savedMore = Array.isArray(filters?.moreProjectsDatabaseIds) ? (filters.moreProjectsDatabaseIds as string[]) : [];
  const saved = savedFirst ? [savedFirst, ...savedMore] : savedMore;
  const listed = new Set(databases.map((d) => d.id));
  // The saved databases show as selected when the list still holds them.
  const picked = changed ?? new Set(saved.filter((id) => listed.has(id)));
  // A cut list says nothing about a database that it does not hold: that one stays saved.
  const kept = list.data?.truncated ? saved.filter((id) => !listed.has(id)) : [];
  const target = [...new Set([...picked, ...kept, ...(found ? [found.id] : [])])];
  // The saved databases that go out of scope: the title when the list has it.
  const lost = saved.filter((id) => !target.includes(id));
  const removes = lost.length > 0;
  const commit = () => {
    // The first database keeps its place. The server compares the list in order, so the rest is sorted.
    const first = savedFirst && target.includes(savedFirst) ? savedFirst : target[0];
    const more = target.filter((id) => id !== first).sort();
    void save({ projectsDatabaseId: first, ...(more.length || savedMore.length ? { moreProjectsDatabaseIds: more } : {}) });
  };

  const next = async () => {
    setError(undefined);
    if (link.trim()) {
      setPending('checking');
      const outcome = await resolveLink(link.trim());
      if (!mounted.current) return;
      if (outcome.ok) {
        setFound(outcome.data);
        setPending('link');
      } else {
        setLinkError(outcome.status === 422 && outcome.message ? outcome.message : t.linkFailed(outcome.status));
        setPending(null);
      }
      return;
    }
    if (target.length > MAX_DATABASES) return setChoiceError(t.tooManyDatabases(MAX_DATABASES));
    if (!target.length) {
      // With no list the link field is the only input; otherwise the list is what is missing.
      if (!databases.length) return setLinkError(t.chooseOne);
      setChoiceError(t.chooseOne);
      root.current?.querySelector<HTMLElement>('input')?.focus();
      return;
    }
    if (removes) setPending('removal');
    else commit();
  };
  const useFound = () => {
    if (target.length > MAX_DATABASES) {
      setFound(undefined);
      setPending(null);
      setChoiceError(t.tooManyDatabases(MAX_DATABASES));
    } else if (removes) setPending('removal');
    else commit();
  };

  const nextButton = (
    <>
      <Button key="close" variant="secondary" onClick={onClose}>
        {c.close}
      </Button>
      <Button key="next" disabled={list.isPending || list.isError} loading={saving || pending === 'checking'} onClick={() => void next()}>
        {c.next}
      </Button>
    </>
  );

  let body;
  if (list.isPending) {
    body = (
      <p role="status" aria-busy="true" className="text-body text-text-secondary">
        {t.loading}
      </p>
    );
  } else if (list.isError) {
    const status = list.error instanceof ApiError ? list.error.status : 0;
    body = (
      <div className="space-y-3">
        <p role="alert" className="text-body text-error-fg">
          {t.listFailed(t.databasesWhat, s.sourceName('teamos'), status)}
        </p>
        <Button variant="secondary" onClick={() => void list.refetch()}>
          {t.tryAgain}
        </Button>
      </div>
    );
  } else if (pending === 'link' && found) {
    body = (
      <ConfirmPanel title={t.linkConfirmTitle(found.title)} confirmLabel={t.useDatabase} cancelLabel={t.changeLink} focus="confirm" busy={saving} error={error} onConfirm={useFound} onCancel={() => {
          setFound(undefined);
          setPending(null);
        }}>
        {t.linkConfirmBody}
      </ConfirmPanel>
    );
  } else if (pending === 'removal') {
    body = <RemovalWarning message={t.removalDatabases(databases.filter((d) => lost.includes(d.id)).map((d) => d.title), lost.filter((id) => !listed.has(id)).length)} busy={saving} error={error} onConfirm={commit} onCancel={() => setPending(null)} />;
  } else {
    body = (
      <div className="space-y-4">
        {databases.length === 0 ? (
          <div className="space-y-3">
            <p className="text-label text-text-primary">{t.emptyTitle}</p>
            <p className="text-body text-text-secondary">{t.emptyBody}</p>
            <Button variant="secondary" loading={list.isFetching} onClick={() => void list.refetch()}>
              {t.refresh}
            </Button>
          </div>
        ) : (
          <fieldset className="space-y-2" aria-describedby={choiceError ? 'database-error' : undefined}>
            <legend className="text-label text-text-primary">{t.databasesLegend}</legend>
            <p className="text-caption text-text-secondary">{t.databasesHelp}</p>
            {databases.length > 10 && (
              <label htmlFor="database-search" className="sr-only">
                {t.search}
              </label>
            )}
            {databases.length > 10 && (
              <input
                id="database-search"
                type="search"
                placeholder={t.search}
                autoComplete="off"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                className="block h-9 w-full rounded-md border border-border-control bg-bg-surface px-3 text-body hover:border-border-strong"
              />
            )}
            {databases.length > 10 && (
              <p role="status" className="text-caption text-text-secondary">
                {shown.length ? t.count(shown.length, databases.length) : t.noMatch}
              </p>
            )}
            {list.data?.truncated && <p className="text-caption text-text-secondary">{t.truncated}</p>}
            {choiceError && (
              <p id="database-error" role="alert" className="text-caption text-error-fg">
                {choiceError}
              </p>
            )}
            <div className="max-h-56 space-y-1 overflow-y-auto">
              {shown.map((d) => (
                <label key={d.id} className="flex min-h-6 items-start gap-2 text-body">
                  <input
                    type="checkbox"
                    className="mt-1"
                    checked={picked.has(d.id)}
                    onChange={() => {
                      setChanged(new Set(picked.has(d.id) ? [...picked].filter((id) => id !== d.id) : [...picked, d.id]));
                      setFound(undefined);
                      setChoiceError(undefined);
                      setLinkError(undefined);
                    }}
                  />
                  <span>
                    {d.title}
                    {d.parentTitle && (
                      <>
                        {' '}
                        <span className="text-text-secondary">{t.inParent(d.parentTitle)}</span>
                      </>
                    )}
                  </span>
                </label>
              ))}
            </div>
          </fieldset>
        )}
        {error && (
          <p role="alert" className="text-body text-error-fg">
            {error}
          </p>
        )}
        <LinkField value={link} error={linkError} onChange={(v) => {
          setLink(v);
          setFound(undefined);
          setLinkError(undefined);
        }} />
        <p className="text-caption text-text-secondary">{t.pagesScope}</p>
      </div>
    );
  }

  return (
    <div ref={root}>
      {body}
      {!pending || pending === 'checking' ? <Footer el={footerEl}>{nextButton}</Footer> : null}
    </div>
  );
}

function LinkField({ value, error, onChange }: { value: string; error?: string; onChange: (v: string) => void }) {
  return (
    <div>
      <label htmlFor="notion-link" className="text-label text-text-primary">
        {t.linkLabel}
      </label>
      <input
        id="notion-link"
        type="text"
        autoComplete="off"
        spellCheck={false}
        maxLength={2048}
        value={value}
        aria-invalid={error ? true : undefined}
        aria-describedby={`notion-link-help${error ? ' notion-link-error' : ''}`}
        onChange={(e) => onChange(e.target.value)}
        className={`mt-1 block h-9 w-full rounded-md border bg-bg-surface px-3 text-body ${error ? 'border-error' : 'border-border-control hover:border-border-strong'}`}
      />
      <p id="notion-link-help" className="mt-1 text-caption text-text-secondary">
        {t.linkHelp}
      </p>
      {error && (
        <p id="notion-link-error" role="alert" className="mt-1 text-caption text-error-fg">
          {error}
        </p>
      )}
    </div>
  );
}
