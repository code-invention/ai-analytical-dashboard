import { useEffect, useRef, useState, type FormEvent } from 'react';
import { CircleAlert, Users } from 'lucide-react';
import { PageHeader } from '@/components/shell/PageHeader';
import { Initials } from '@/components/ui/icon-tile';
import { Button } from '@/components/ui/button';
import { Dialog } from '@/components/ui/dialog';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { SkeletonText } from '@/components/ui/skeleton';
import { useToast } from '@/components/ui/toast';
import { ApiError } from './api';
import { useSetIdentities, useUnmatchedPeople, type Identity, type UnmatchedPerson } from './people-api';
import { SourceTag } from './SourceTag';
import { mappingStrings as m, peopleStrings as s } from './strings';

const TH = 'h-9.5 whitespace-nowrap px-5 font-mono text-overline uppercase text-text-muted';
// The source keys of the API with their display names.
const SOURCES = [
  { key: 'entra', name: 'Entra ID' },
  { key: 'moco', name: 'MOCO' },
  { key: 'jira', name: 'Jira' },
];
const sourceName = (key: string) => SOURCES.find((x) => x.key === key)?.name ?? m.source(key);

export function PeopleMapping() {
  return <PeopleMappingScreen />;
}

function PeopleMappingScreen() {
  const people = useUnmatchedPeople();
  const toast = useToast();
  const [error, setError] = useState('');
  const [editing, setEditing] = useState<UnmatchedPerson | null>(null);
  const pendingFocus = useRef(false);

  // The saved row leaves the list and takes the focus with it: the heading is stable.
  useEffect(() => {
    if (!pendingFocus.current || editing) return;
    document.getElementById('people-heading')?.focus();
    pendingFocus.current = false;
  });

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
      <section aria-labelledby="people-heading">
        <h2 id="people-heading" tabIndex={-1} className="mb-3 text-heading-3 text-text-primary">
          {s.listTitle}
        </h2>
        {people.isPending && (
          <div role="status">
            <SkeletonText lines={3} />
          </div>
        )}
        {people.isError && (
          <ErrorState title={s.loadFailedTitle} description={m.loadFailedBody} onRetry={() => void people.refetch()} />
        )}
        {people.isSuccess && people.data.length === 0 && (
          <EmptyState compact icon={<Users className="size-5" />} title={s.empty} description={s.emptyBody} />
        )}
        {people.isSuccess && people.data.length > 0 && (
          <div className="overflow-hidden rounded-lg border border-border-default bg-bg-surface shadow-card">
            <table className="w-full text-left text-body">
              <caption className="sr-only">{s.caption}</caption>
              <thead>
                <tr className="bg-bg-subtle">
                  {[s.columnName, s.columnEmail, s.columnSources, m.columnActions].map((h) => (
                    <th key={h} scope="col" className={TH}>
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {people.data.map((person) => (
                  <tr key={person.id} className="border-t border-border-subtle transition-colors hover:bg-bg-subtle">
                    <td className="px-5 py-3 text-label">
                      <span className="flex items-center gap-3">
                        <Initials name={person.name} />
                        {person.name}
                      </span>
                    </td>
                    <td className="px-5 py-3 text-text-secondary">{person.email ?? s.noEmail}</td>
                    <td className="px-5 py-3">
                      {person.sources.length === 0 ? (
                        <span className="text-text-secondary">{s.noSources}</span>
                      ) : (
                        <ul className="flex flex-wrap gap-1">
                          {person.sources.map((source) => (
                            <li key={source}>
                              <SourceTag source={source} name={sourceName(source)} />
                            </li>
                          ))}
                        </ul>
                      )}
                    </td>
                    <td className="px-5 py-3">
                      <Button
                        size="sm"
                        variant="secondary"
                        aria-label={s.setLabel(person.name)}
                        onClick={() => setEditing(person)}
                      >
                        {s.setIdentities}
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {editing && (
        <IdentityDialog
          person={editing}
          onClose={() => setEditing(null)}
          onDone={(message, stale) => {
            setEditing(null);
            pendingFocus.current = true;
            if (stale) setError(message);
            else {
              setError('');
              toast.success(message);
            }
          }}
        />
      )}
    </>
  );
}

// Errors show inline: the toast region is not in the top layer of a modal dialog.
function IdentityDialog({
  person,
  onClose,
  onDone,
}: {
  person: UnmatchedPerson;
  onClose: () => void;
  // stale: the person is gone, so the screen shows the message as an error.
  onDone: (message: string, stale: boolean) => void;
}) {
  const [ids, setIds] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  // A 500 error is not a problem of a field, so it does not mark the fields.
  const [fieldError, setFieldError] = useState(false);
  const first = useRef<HTMLInputElement>(null);
  const save = useSetIdentities();

  // A close during the request would drop the result callbacks.
  const close = () => {
    if (!save.isPending) onClose();
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const identities: Identity[] = SOURCES.flatMap(({ key }) => {
      const externalId = (ids[key] ?? '').trim();
      return externalId ? [{ source: key, externalId }] : [];
    });
    const invalid =
      identities.length === 0 ? s.idRequired : identities.some((i) => i.externalId.length > 200) ? s.idTooLong : null;
    setError(invalid);
    setFieldError(invalid !== null);
    if (invalid) return first.current?.focus();
    save.mutate(
      { personId: person.id, identities },
      {
        onSuccess: () => onDone(s.saved(person.name), false),
        onError: (err) => {
          const status = err instanceof ApiError ? err.status : 0;
          if (status === 404) return onDone(s.gone, true);
          setError(status === 422 ? s.unknown : m.failed);
          setFieldError(status === 422);
          first.current?.focus();
        },
      },
    );
  };

  return (
    <Dialog
      open
      title={s.setIdentities}
      onRequestClose={close}
      footer={
        <>
          <Button variant="secondary" aria-disabled={save.isPending || undefined} onClick={close}>
            {s.cancel}
          </Button>
          <Button type="submit" form="set-identities" loading={save.isPending}>
            {s.save}
          </Button>
        </>
      }
    >
      <form id="set-identities" onSubmit={submit} noValidate>
        <p className="mb-3">{s.dialogIntro(person.name)}</p>
        <p className="mb-3 text-text-secondary">
          {s.currentSources(person.sources.length ? person.sources.map(sourceName).join(', ') : s.noSources)}
        </p>
        {SOURCES.map(({ key, name }, index) => (
          <div key={key} className="mb-3">
            <label htmlFor={`identity-${key}`} className="mb-1.5 block text-label text-text-primary">
              {s.idLabel(name)}
            </label>
            <input
              id={`identity-${key}`}
              ref={index === 0 ? first : undefined}
              value={ids[key] ?? ''}
              onChange={(e) => setIds({ ...ids, [key]: e.target.value })}
              aria-invalid={fieldError ? true : undefined}
              aria-describedby={error ? 'identity-error' : undefined}
              className={`block h-9 w-full rounded-md border bg-bg-surface px-3 text-body ${
                fieldError ? 'border-error' : 'border-border-control hover:border-border-strong'
              }`}
            />
          </div>
        ))}
        {error && (
          <p id="identity-error" role="alert" className="text-caption text-error-fg">
            {error}
          </p>
        )}
      </form>
    </Dialog>
  );
}
