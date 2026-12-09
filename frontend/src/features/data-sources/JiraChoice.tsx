import { useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ApiError, apiJson } from '@/api/client';
import { useConnectors } from './api';
import { Button } from '@/components/ui/button';
import { connectStrings as c } from './connect-strings';
import { manageStrings as m } from './manage-strings';
import { Footer, RemovalWarning, useGuard, useRefocus, useSave, type StepProps } from './StepParts';
import type { JiraProject } from './sync';
import { dataSourcesStrings as s } from './strings';
import { syncStrings as t } from './sync-strings';

// Step 3 for Jira: the project list of REQ-010. TAL is listed and cannot be selected (REQ-004).
export function JiraChoice(props: StepProps) {
  const { tenantId, guardRef, footerEl, headingRef, onClose } = props;
  const list = useQuery({
    queryKey: ['admin', 'source-lists', tenantId, 'jira'],
    queryFn: () => apiJson<JiraProject[]>('/api/admin/connectors/jira/projects'),
    retry: false,
    gcTime: 0,
  });
  const root = useRef<HTMLDivElement>(null);
  const [changed, setChanged] = useState<Set<string>>();
  const [empty, setEmpty] = useState(false);
  const [removal, setRemoval] = useState(false);
  const [removed, setRemoved] = useState<Set<string>>(new Set());
  const { saving, error, save } = useSave(props);
  useRefocus(removal, root, headingRef);
  useGuard(guardRef, saving, removal && !saving ? () => setRemoval(false) : undefined);

  const projects = list.data ?? [];
  const picked = changed ?? new Set(projects.filter((p) => p.selected && p.selectable).map((p) => p.key));
  // The saved keys come from the connector. The list marks only the projects that it returns.
  const savedFilter = useConnectors(tenantId).data?.find((c) => c.source === 'jira')?.filters?.projects;
  const saved = new Set([...(Array.isArray(savedFilter) ? (savedFilter as string[]) : []), ...projects.filter((p) => p.selected).map((p) => p.key)]);
  // A saved key that the list does not return (archived, unreadable) stays in the PUT unless the Admin removes it (REQ-091).
  const listed = new Set(projects.map((p) => p.key));
  const unlisted = [...saved].filter((key) => !listed.has(key)).sort();
  const kept = unlisted.filter((key) => !removed.has(key));
  // A saved project that is not selected now, or an unlisted one that the Admin removes: its data goes at the next reconciliation.
  const dropped = [...projects.filter((p) => saved.has(p.key) && !picked.has(p.key)).map((p) => p.name), ...unlisted.filter((key) => removed.has(key))];
  // Sorted: the server compares lists in order, and the same set in another order would queue a needless reconcile.
  // The removal warning is the confirmation: only then does the PUT carry confirmRemoval, so the reconcile does not stop at the guard for these projects (REQ-009).
  const commit = () => void save({ projects: [...picked, ...kept].sort(), ...(removal && dropped.length ? { confirmRemoval: true } : {}) });
  const next = () => {
    if (!picked.size) return setEmpty(true);
    if (dropped.length) setRemoval(true);
    else commit();
  };
  const toggle = (key: string) => {
    const copy = new Set(picked);
    if (!copy.delete(key)) copy.add(key);
    setChanged(copy);
    setEmpty(false);
  };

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
          {t.listFailed(t.projectsWhat, s.sourceName('jira'), status)}
        </p>
        <Button variant="secondary" onClick={() => void list.refetch()}>
          {t.tryAgain}
        </Button>
      </div>
    );
  } else if (removal) {
    body = <RemovalWarning message={t.removalProjects(dropped)} busy={saving} error={error} onConfirm={commit} onCancel={() => setRemoval(false)} />;
  } else {
    body = (
      <fieldset className="space-y-2" aria-describedby={empty ? 'jira-empty' : undefined}>
        <legend className="text-label text-text-primary">{t.projectsLegend}</legend>
        <p className="text-caption text-text-secondary">{t.projectsHelp}</p>
        <div className="max-h-56 space-y-1 overflow-y-auto">
          {projects.map((p) => (
            <div key={p.key}>
              <label className="flex min-h-6 items-start gap-2 text-body">
                <input
                  type="checkbox"
                  className="mt-1"
                  checked={picked.has(p.key)}
                  disabled={!p.selectable}
                  aria-describedby={p.selectable ? undefined : `reason-${p.key}`}
                  onChange={() => toggle(p.key)}
                />
                <span className={p.selectable ? undefined : 'text-text-disabled'}>{p.name}</span>
              </label>
              {!p.selectable && (
                <p id={`reason-${p.key}`} className="ml-6 text-caption text-text-secondary">
                  {t.excludedReason}
                </p>
              )}
            </div>
          ))}
        </div>
        {!!unlisted.length && (
          <fieldset className="space-y-1" aria-describedby="jira-kept-help">
            <legend className="text-label text-text-primary">{m.keptHeading}</legend>
            <p id="jira-kept-help" className="text-caption text-text-secondary">
              {m.keptHelp}
            </p>
            {unlisted.map((key) => (
              <label key={key} className="flex min-h-6 items-center gap-2 text-body">
                <input
                  type="checkbox"
                  checked={removed.has(key)}
                  onChange={() => setRemoved((all) => new Set(all.has(key) ? [...all].filter((k) => k !== key) : [...all, key]))}
                />
                {m.removeProject(key)}
              </label>
            ))}
          </fieldset>
        )}
        {empty && (
          <p id="jira-empty" role="alert" className="text-caption text-error-fg">
            {t.selectOne}
          </p>
        )}
        {error && (
          <p role="alert" className="text-body text-error-fg">
            {error}
          </p>
        )}
      </fieldset>
    );
  }

  return (
    <div ref={root}>
      {body}
      {!removal && (
        <Footer el={footerEl}>
          <Button key="close" variant="secondary" onClick={onClose}>
            {c.close}
          </Button>
          <Button key="next" disabled={list.isPending || list.isError} loading={saving} onClick={next}>
            {c.next}
          </Button>
        </Footer>
      )}
    </div>
  );
}
