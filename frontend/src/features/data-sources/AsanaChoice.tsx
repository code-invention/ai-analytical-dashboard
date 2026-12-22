import { useEffect, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ApiError, apiJson } from '@/api/client';
import { useConnectors } from './api';
import { Button } from '@/components/ui/button';
import { connectStrings as c } from './connect-strings';
import { Footer, RemovalWarning, useGuard, useRefocus, useSave, type StepProps } from './StepParts';
import type { AsanaItem } from './sync';
import { dataSourcesStrings as s } from './strings';
import { syncStrings as t } from './sync-strings';

const field = 'block h-9 w-full rounded-md border border-border-control bg-bg-surface px-3 text-body hover:border-border-strong';
const base = '/api/admin/connectors/asana';

function Failed({ what, error, onRetry }: { what: string; error: unknown; onRetry: () => void }) {
  return (
    <div className="space-y-3">
      <p role="alert" className="text-body text-error-fg">
        {t.listFailed(what, s.sourceName('asana'), error instanceof ApiError ? error.status : 0)}
      </p>
      <Button variant="secondary" onClick={onRetry}>
        {t.tryAgain}
      </Button>
    </div>
  );
}

// Step 3 for Asana: the workspace, then its projects (REQ-098). The Admin selects the projects; AIAD imports their tasks.
export function AsanaChoice(props: StepProps) {
  const { tenantId, guardRef, footerEl, headingRef, onClose } = props;
  const workspaces = useQuery({
    queryKey: ['admin', 'source-lists', tenantId, 'asana-workspaces'],
    queryFn: () => apiJson<AsanaItem[]>(`${base}/workspaces`),
    retry: false,
    gcTime: 0,
  });
  const savedFilters = useConnectors(tenantId).data?.find((x) => x.source === 'asana')?.filters;
  const savedWorkspace = typeof savedFilters?.workspaceGid === 'string' ? savedFilters.workspaceGid : undefined;
  const savedProjects = Array.isArray(savedFilters?.projects) ? (savedFilters.projects as string[]) : [];

  const spaces = workspaces.data ?? [];
  const [chosen, setChosen] = useState<string>();
  // One workspace is the choice. With more, the saved one is the start value.
  const workspace = spaces.length === 1 ? spaces[0].id : (chosen ?? (spaces.some((w) => w.id === savedWorkspace) ? savedWorkspace : undefined));
  const list = useQuery({
    queryKey: ['admin', 'source-lists', tenantId, 'asana-projects', workspace],
    queryFn: () => apiJson<AsanaItem[]>(`${base}/projects?workspace=${encodeURIComponent(workspace ?? '')}`),
    enabled: !!workspace,
    retry: false,
    gcTime: 0,
  });

  const root = useRef<HTMLDivElement>(null);
  const selectAll = useRef<HTMLInputElement>(null);
  const [changed, setChanged] = useState<Set<string>>();
  const [message, setMessage] = useState<string>();
  const [query, setQuery] = useState('');
  const [removal, setRemoval] = useState(false);
  const { saving, error, save } = useSave(props);
  useRefocus(removal, root, headingRef);
  useGuard(guardRef, saving, removal && !saving ? () => setRemoval(false) : undefined);

  const projects = list.data ?? [];
  const listed = new Set(projects.map((p) => p.id));
  const sameWorkspace = workspace === savedWorkspace;
  const picked = changed ?? new Set(sameWorkspace ? savedProjects.filter((id) => listed.has(id)) : []);
  // A saved project that the list does not return (archived) stays in the PUT; a new workspace drops every saved project.
  const kept = sameWorkspace ? savedProjects.filter((id) => !listed.has(id)) : [];
  const dropped = sameWorkspace ? projects.filter((p) => savedProjects.includes(p.id) && !picked.has(p.id)).map((p) => p.name) : [];
  const workspaceChanged = !sameWorkspace && savedProjects.length > 0;
  const loses = dropped.length > 0 || workspaceChanged;

  const shown = projects.filter((p) => p.name.toLowerCase().includes(query.trim().toLowerCase()));
  const allShown = shown.length > 0 && shown.every((p) => picked.has(p.id));
  const someShown = shown.some((p) => picked.has(p.id));
  useEffect(() => {
    if (selectAll.current) selectAll.current.indeterminate = someShown && !allShown;
  }, [someShown, allShown]);

  // The removal warning is the confirmation: only then does the PUT carry confirmRemoval (REQ-091, REQ-009).
  // Sorted: the server compares lists in order.
  const commit = () => void save({ workspaceGid: workspace, projects: [...picked, ...kept].sort(), ...(removal && loses ? { confirmRemoval: true } : {}) });
  const next = () => {
    if (!workspace) return setMessage(t.selectWorkspace);
    if (!picked.size) return setMessage(t.selectOne);
    if (loses) setRemoval(true);
    else commit();
  };
  const update = (ids: Set<string>) => {
    setChanged(ids);
    setMessage(undefined);
  };
  const toggle = (id: string) => update(new Set(picked.has(id) ? [...picked].filter((x) => x !== id) : [...picked, id]));
  const toggleAll = () => update(new Set(allShown ? [...picked].filter((id) => !shown.some((p) => p.id === id)) : [...picked, ...shown.map((p) => p.id)]));

  let projectsBody = null;
  if (workspace && list.isPending) {
    projectsBody = (
      <p role="status" aria-busy="true" className="text-body text-text-secondary">
        {t.loading}
      </p>
    );
  } else if (list.isError) {
    projectsBody = <Failed what={t.projectsWhat} error={list.error} onRetry={() => void list.refetch()} />;
  } else if (workspace && projects.length === 0) {
    projectsBody = (
      <div className="space-y-3">
        <p className="text-body text-text-secondary">{t.noProject}</p>
        <Button variant="secondary" loading={list.isFetching} onClick={() => void list.refetch()}>
          {t.refresh}
        </Button>
      </div>
    );
  } else if (workspace) {
    projectsBody = (
      <fieldset className="space-y-2" aria-describedby={message ? 'asana-message' : undefined}>
        <legend className="text-label text-text-primary">{t.asanaProjectsLegend}</legend>
        <p className="text-caption text-text-secondary">{t.asanaProjectsHelp}</p>
        {projects.length > 10 && (
          <>
            <label htmlFor="asana-search" className="sr-only">
              {t.searchProjects}
            </label>
            <input id="asana-search" type="search" placeholder={t.searchProjects} autoComplete="off" value={query} onChange={(e) => setQuery(e.target.value)} className={field} />
            <p role="status" className="text-caption text-text-secondary">
              {shown.length ? t.projectCount(shown.length, projects.length) : t.noProjectMatch}
            </p>
          </>
        )}
        <label className="flex min-h-6 items-center gap-2 text-label">
          <input ref={selectAll} type="checkbox" checked={allShown} disabled={!shown.length} onChange={toggleAll} />
          {t.selectAll}
        </label>
        <div className="max-h-56 space-y-1 overflow-y-auto">
          {shown.map((p) => (
            <label key={p.id} className="flex min-h-6 items-start gap-2 text-body">
              <input type="checkbox" className="mt-1" checked={picked.has(p.id)} onChange={() => toggle(p.id)} />
              {p.name}
            </label>
          ))}
        </div>
      </fieldset>
    );
  }

  let body;
  if (workspaces.isPending) {
    body = (
      <p role="status" aria-busy="true" className="text-body text-text-secondary">
        {t.loading}
      </p>
    );
  } else if (workspaces.isError) {
    body = <Failed what={t.workspacesWhat} error={workspaces.error} onRetry={() => void workspaces.refetch()} />;
  } else if (!spaces.length) {
    body = (
      <div className="space-y-3">
        <p className="text-body text-text-secondary">{t.noWorkspace}</p>
        <Button variant="secondary" loading={workspaces.isFetching} onClick={() => void workspaces.refetch()}>
          {t.refresh}
        </Button>
      </div>
    );
  } else if (removal) {
    body = <RemovalWarning message={workspaceChanged ? t.removalWorkspace : t.removalAsana(dropped)} busy={saving} error={error} onConfirm={commit} onCancel={() => setRemoval(false)} />;
  } else {
    body = (
      <div className="space-y-4">
        {spaces.length > 1 ? (
          <div>
            <label htmlFor="asana-workspace" className="text-label text-text-primary">
              {t.workspaceLabel}
            </label>
            <select
              id="asana-workspace"
              value={workspace ?? ''}
              aria-describedby={message === t.selectWorkspace ? 'asana-message' : undefined}
              onChange={(e) => {
                setChosen(e.target.value);
                setChanged(undefined);
                setQuery('');
                setMessage(undefined);
              }}
              className={`${field} mt-1`}
            >
              {!workspace && <option value="">{t.workspacePlaceholder}</option>}
              {spaces.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name}
                </option>
              ))}
            </select>
          </div>
        ) : (
          <p className="text-body">
            <span className="text-label text-text-primary">{t.workspaceLabel}: </span>
            {spaces[0].name}
          </p>
        )}
        {projectsBody}
        {message && (
          <p id="asana-message" role="alert" className="text-caption text-error-fg">
            {message}
          </p>
        )}
        {error && (
          <p role="alert" className="text-body text-error-fg">
            {error}
          </p>
        )}
      </div>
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
          <Button key="next" disabled={workspaces.isPending || workspaces.isError || !spaces.length || (!!workspace && (list.isPending || list.isError))} loading={saving} onClick={next}>
            {c.next}
          </Button>
        </Footer>
      )}
    </div>
  );
}
