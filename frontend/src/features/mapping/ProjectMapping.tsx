import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { CircleAlert, FolderKanban, Link2 } from 'lucide-react';
import { PageHeader } from '@/components/shell/PageHeader';
import { Button } from '@/components/ui/button';
import { Dialog } from '@/components/ui/dialog';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { SkeletonText } from '@/components/ui/skeleton';
import { useToast } from '@/components/ui/toast';
import {
  ApiError,
  ConflictError,
  LinkError,
  useCreateClient,
  useDecideSuggestion,
  useLinkRecord,
  useRegistryClients,
  useSuggestions,
  useUnlinkedRecords,
  type RegistryClient,
  type UnlinkedRecord,
} from './api';
import { Confidence, SourceTag as Tag } from './SourceTag';
import { mappingStrings as m, projectStrings as s } from './strings';

const TH = 'h-9.5 whitespace-nowrap px-5 font-mono text-overline uppercase text-text-muted';
const H2 = 'mb-3 text-heading-3 text-text-primary';
const ROW = 'border-t border-border-subtle transition-colors hover:bg-bg-subtle';
const FIELD = 'block h-9 w-full rounded-md border bg-bg-surface px-3 text-body';

function DataTable({ caption, heads, children }: { caption: string; heads: string[]; children: ReactNode }) {
  return (
    <div className="overflow-hidden rounded-lg border border-border-default bg-bg-surface shadow-card">
      <table className="w-full text-left text-body">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr className="bg-bg-subtle">
            {heads.map((h) => (
              <th key={h} scope="col" className={TH}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

// One query state for a section: skeleton, error with retry, or the empty state.
function Section({
  id,
  title,
  query,
  failedTitle,
  empty,
  children,
}: {
  id: string;
  title: string;
  query: {
    isPending: boolean;
    isError: boolean;
    isSuccess: boolean;
    data?: unknown[];
    refetch: () => unknown;
  };
  failedTitle: string;
  empty: { icon: ReactNode; title: string; body: string };
  children: ReactNode;
}) {
  return (
    <section aria-labelledby={`${id}-heading`} className="mt-8 first:mt-0">
      <h2 id={`${id}-heading`} tabIndex={-1} className={H2}>
        {title}
      </h2>
      {query.isPending && (
        <div role="status">
          <SkeletonText lines={3} />
        </div>
      )}
      {query.isError && (
        <ErrorState title={failedTitle} description={m.loadFailedBody} onRetry={() => void query.refetch()} />
      )}
      {query.isSuccess && query.data?.length === 0 && (
        <EmptyState compact icon={empty.icon} title={empty.title} description={empty.body} />
      )}
      {query.isSuccess && (query.data?.length ?? 0) > 0 && children}
    </section>
  );
}

const SourceTag = ({ source }: { source: string }) => <Tag source={source} name={m.source(source)} />;

export function ProjectMapping() {
  return <ProjectMappingScreen />;
}

function ProjectMappingScreen() {
  const suggestions = useSuggestions('projects');
  const projects = useRegistryClients('projects');
  const unlinked = useUnlinkedRecords('projects');
  const decide = useDecideSuggestion();
  const create = useCreateClient('projects');
  const toast = useToast();
  const [error, setError] = useState('');
  const [linking, setLinking] = useState<UnlinkedRecord | null>(null);
  const busy = decide.isPending || create.isPending;
  const noProject = projects.isSuccess && projects.data.length === 0;

  // The acted row unmounts and takes the focus with it: the heading of its section is stable.
  const pendingFocus = useRef<string | null>(null);
  const focusHeading = (id: string) => {
    pendingFocus.current = id;
  };
  // Runs after a closing dialog has given the focus back to its opener, so the heading wins.
  useEffect(() => {
    if (!pendingFocus.current || linking) return;
    document.getElementById(`${pendingFocus.current}-heading`)?.focus();
    pendingFocus.current = null;
  });

  const done = (message: string, section: string) => {
    setError('');
    toast.success(message);
    focusHeading(section);
  };
  // A 404 or 409 means another Admin changed the lists and the reload drops the row; after any failure the heading holds the focus.
  const fail = (err: unknown, conflict: string, gone: string, section: string) => {
    const status = err instanceof ApiError ? err.status : 0;
    setError(status === 409 ? conflict : status === 404 ? gone : m.failed);
    focusHeading(section);
  };

  return (
    <>
      <PageHeader title={s.title} meta={s.meta} />
      <div role="alert">
        {error && (
          <p className="mb-4 flex items-start gap-3 rounded-lg border border-error-border bg-error-bg p-4 text-body text-error-fg">
            <CircleAlert aria-hidden="true" className="size-4 shrink-0" />
            {error}
          </p>
        )}
      </div>
      <Section
        id="suggestions"
        title={m.suggestionsTitle}
        query={suggestions}
        failedTitle={m.loadFailedTitle}
        empty={{
          icon: <Link2 className="size-5" />,
          title: m.suggestionsEmpty,
          body: s.suggestionsEmptyBody,
        }}
      >
        <DataTable
          caption={s.suggestionsCaption}
          heads={[s.columnSource, s.columnProject, m.columnConfidence, m.columnReason, m.columnActions]}
        >
          {suggestions.data?.map((sg) => {
            const record = sg.sourceRecord.name;
            const project = sg.aiadRecord.name;
            const act = (action: 'confirm' | 'reject') =>
              decide.mutate(
                { id: sg.id, action },
                {
                  onSuccess: () =>
                    done(action === 'confirm' ? s.confirmed(record, project) : m.rejected(record), 'suggestions'),
                  onError: (err) => fail(err, m.decided, m.gone, 'suggestions'),
                },
              );
            return (
              <tr key={sg.id} className={ROW}>
                <td className="px-5 py-3">
                  <div className="flex items-center gap-2">
                    <SourceTag source={sg.sourceRecord.source} />
                    <span className="text-label">{record}</span>
                  </div>
                </td>
                <td className="px-5 py-3 text-label">{project}</td>
                <td className="px-5 py-3">
                  <Confidence value={sg.confidence} text={m.confidence(sg.confidence)} />
                </td>
                <td className="px-5 py-3 text-text-secondary">{sg.reason}</td>
                <td className="px-5 py-3">
                  <div className="flex gap-2">
                    <Button
                      size="sm"
                      disabled={busy}
                      aria-label={s.confirmLabel(record, project)}
                      onClick={() => act('confirm')}
                    >
                      {m.confirm}
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={busy}
                      aria-label={s.rejectLabel(record, project)}
                      onClick={() => act('reject')}
                    >
                      {m.reject}
                    </Button>
                  </div>
                </td>
              </tr>
            );
          })}
        </DataTable>
      </Section>
      <Section
        id="projects"
        title={s.projectsTitle}
        query={projects}
        failedTitle={s.projectsLoadFailedTitle}
        empty={{
          icon: <FolderKanban className="size-5" />,
          title: s.projectsEmpty,
          body: s.projectsEmptyBody,
        }}
      >
        <DataTable caption={s.projectsCaption} heads={[s.columnName, s.columnLinks]}>
          {projects.data?.map((project) => (
            <tr key={project.id} className={ROW}>
              <td className="px-5 py-3 text-label">{project.name}</td>
              <td className="px-5 py-3">
                {project.links.length === 0 ? (
                  <span className="text-text-secondary">{s.noLinks}</span>
                ) : (
                  <ul className="flex flex-col gap-1">
                    {project.links.map((link) => (
                      <li key={`${link.source}-${link.sourceId}`} className="flex items-center gap-2">
                        <SourceTag source={link.source} /> <span className="text-label">{link.name}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </td>
            </tr>
          ))}
        </DataTable>
      </Section>
      <Section
        id="unlinked"
        title={s.unlinkedTitle}
        query={unlinked}
        failedTitle={s.unlinkedLoadFailedTitle}
        empty={{
          icon: <Link2 className="size-5" />,
          title: s.unlinkedEmpty,
          body: s.unlinkedEmptyBody,
        }}
      >
        {noProject && (
          <p id="link-hint" className="mb-3 text-body text-text-secondary">
            {s.linkNoProject}
          </p>
        )}
        <DataTable caption={s.unlinkedCaption} heads={[s.columnSource, m.columnRecord, m.columnActions]}>
          {unlinked.data?.map((record) => (
            <tr key={`${record.source}-${record.sourceId}`} className={ROW}>
              <td className="px-5 py-3">
                <SourceTag source={record.source} />
              </td>
              <td className="px-5 py-3 text-label">{record.name}</td>
              <td className="px-5 py-3">
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    disabled={busy}
                    aria-label={s.createLabel(record.name)}
                    onClick={() =>
                      create.mutate(record, {
                        onSuccess: () => done(s.created(record.name), 'unlinked'),
                        onError: (err) =>
                          fail(
                            err,
                            err instanceof ConflictError && err.reason === 'name' ? s.nameTaken : s.alreadyLinked,
                            m.failed,
                            'unlinked',
                          ),
                      })
                    }
                  >
                    {s.createProject}
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={busy || !projects.isSuccess || noProject}
                    aria-describedby={noProject ? 'link-hint' : undefined}
                    aria-label={s.linkLabel(record.name)}
                    onClick={() => setLinking(record)}
                  >
                    {s.linkToProject}
                  </Button>
                </div>
              </td>
            </tr>
          ))}
        </DataTable>
      </Section>
      {linking && projects.isSuccess && (
        <ProjectLinkDialog
          record={linking}
          projects={projects.data}
          onClose={() => setLinking(null)}
          onDone={(message, stale) => {
            setLinking(null);
            if (stale) {
              setError(message);
              focusHeading('unlinked');
            } else done(message, 'unlinked');
          }}
        />
      )}
    </>
  );
}

interface LinkProps {
  record: UnlinkedRecord;
  projects: RegistryClient[];
  onClose: () => void;
  // stale: another Admin changed the lists, so the screen shows the message as an error.
  onDone: (message: string, stale: boolean) => void;
}

// Errors show inline: the toast region is not in the top layer of a modal dialog.
function ProjectLinkDialog({ record, projects, onClose, onDone }: LinkProps) {
  const [projectId, setProjectId] = useState('');
  const [error, setError] = useState<string | null>(null);
  const select = useRef<HTMLSelectElement>(null);
  const link = useLinkRecord('projects');
  const sorted = [...projects].sort((a, b) => a.name.localeCompare(b.name));

  const invalid = (message: string) => {
    setError(message);
    select.current?.focus();
  };
  // A close during the request would drop the result callbacks.
  const close = () => {
    if (!link.isPending) onClose();
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const project = projects.find((p) => p.id === projectId);
    if (!project) return invalid(s.projectRequired);
    setError(null);
    link.mutate(
      { clientId: project.id, record },
      {
        onSuccess: () => onDone(s.linked(record.name, project.name), false),
        onError: (err) => {
          const status = err instanceof ApiError ? err.status : 0;
          const title = err instanceof LinkError ? err.title : undefined;
          if (status === 409) return onDone(s.alreadyLinked, true);
          if (status === 404)
            return onDone(title === 'Source record not found' ? s.linkRecordGone : s.linkProjectGone, true);
          invalid(status === 422 ? s.linkInvalid : m.failed);
        },
      },
    );
  };

  return (
    <Dialog
      open
      title={s.linkToProject}
      onRequestClose={close}
      footer={
        <>
          <Button variant="secondary" aria-disabled={link.isPending || undefined} onClick={close}>
            {m.cancel}
          </Button>
          <Button type="submit" form="link-project" loading={link.isPending}>
            {m.link}
          </Button>
        </>
      }
    >
      <form id="link-project" onSubmit={submit} noValidate>
        <p className="mb-3">{s.linkIntro(record.name)}</p>
        <label htmlFor="link-project-select" className="mb-1.5 block text-label text-text-primary">
          {s.projectSelectLabel}
        </label>
        <select
          id="link-project-select"
          ref={select}
          value={projectId}
          onChange={(e) => setProjectId(e.target.value)}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? 'link-project-error' : undefined}
          className={`${FIELD} ${error ? 'border-error' : 'border-border-control hover:border-border-strong'}`}
        >
          <option value="">{s.projectSelectPlaceholder}</option>
          {sorted.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
        {error && (
          <p id="link-project-error" role="alert" className="mt-1.5 text-caption text-error-fg">
            {error}
          </p>
        )}
      </form>
    </Dialog>
  );
}
