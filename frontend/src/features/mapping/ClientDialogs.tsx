import { useRef, useState, type FormEvent } from 'react';
import { Button } from '@/components/ui/button';
import { Dialog } from '@/components/ui/dialog';
import {
  ApiError,
  LinkError,
  useDeleteClient,
  useLinkRecord,
  useRenameClient,
  type RegistryClient,
  type UnlinkedRecord,
} from './api';
import { mappingStrings as s } from './strings';

interface Props {
  client: RegistryClient;
  onClose: () => void;
  // The message goes to the toast of the screen.
  onDone: (message: string) => void;
  // The client is gone already: the screen reloads and explains it.
  onGone: () => void;
}

// Errors show inline: the toast region is not in the top layer of a modal dialog.
export function RenameDialog({ client, onClose, onDone, onGone }: Props) {
  const [name, setName] = useState(client.name);
  const [error, setError] = useState<string | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const rename = useRenameClient();

  // A field error moves the focus to the field, also on a second submit of the same input.
  const invalid = (message: string) => {
    setError(message);
    input.current?.focus();
  };

  // A close during the request would drop the result callbacks.
  const close = () => {
    if (!rename.isPending) onClose();
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) return invalid(s.nameRequired);
    if (trimmed.length > 200) return invalid(s.nameTooLong);
    setError(null);
    rename.mutate(
      { id: client.id, name: trimmed },
      {
        onSuccess: () => onDone(s.renamed(trimmed)),
        onError: (err) => {
          const status = err instanceof ApiError ? err.status : 0;
          if (status === 404) return onGone();
          invalid(status === 409 ? s.renameNameTaken : status === 422 ? s.nameRequired : s.failed);
        },
      },
    );
  };

  return (
    <Dialog
      open
      title={s.renameTitle}
      onRequestClose={close}
      initialFocus={input}
      footer={
        <>
          <Button variant="secondary" aria-disabled={rename.isPending || undefined} onClick={close}>
            {s.cancel}
          </Button>
          <Button type="submit" form="rename-client" loading={rename.isPending}>
            {s.save}
          </Button>
        </>
      }
    >
      <form id="rename-client" onSubmit={submit} noValidate>
        <label htmlFor="client-name" className="mb-1.5 block text-label text-text-primary">
          {s.nameLabel}
        </label>
        <input
          id="client-name"
          ref={input}
          value={name}
          onChange={(e) => setName(e.target.value)}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? 'client-name-error' : undefined}
          className={`block h-9 w-full rounded-md border bg-bg-surface px-3 text-body ${
            error ? 'border-error' : 'border-border-control hover:border-border-strong'
          }`}
        />
        {error && (
          <p id="client-name-error" role="alert" className="mt-1.5 text-caption text-error-fg">
            {error}
          </p>
        )}
      </form>
    </Dialog>
  );
}

export function DeleteDialog({ client, onClose, onDone, onGone }: Props) {
  const [error, setError] = useState<string | null>(null);
  const remove = useDeleteClient();

  // A close during the request would drop the result callbacks.
  const close = () => {
    if (!remove.isPending) onClose();
  };

  return (
    <Dialog
      open
      title={s.deleteTitle}
      onRequestClose={close}
      footer={
        <>
          <Button variant="secondary" aria-disabled={remove.isPending || undefined} onClick={close}>
            {s.cancel}
          </Button>
          <Button
            variant="danger"
            loading={remove.isPending}
            onClick={() =>
              remove.mutate(client.id, {
                onSuccess: () => onDone(s.deleted(client.name)),
                onError: (err) => (err instanceof ApiError && err.status === 404 ? onGone() : setError(s.failed)),
              })
            }
          >
            {s.delete}
          </Button>
        </>
      }
    >
      <p>{s.deleteBody(client.name)}</p>
      {error && (
        <p role="alert" className="mt-2 text-caption text-error-fg">
          {error}
        </p>
      )}
    </Dialog>
  );
}

interface LinkProps {
  record: UnlinkedRecord;
  clients: RegistryClient[];
  onClose: () => void;
  // The message goes to the toast of the screen.
  onDone: (message: string) => void;
  // The client or the record is gone, or another Admin linked the record: the screen reloads and explains it.
  onStale: (message: string) => void;
}

export function LinkDialog({ record, clients, onClose, onDone, onStale }: LinkProps) {
  const [clientId, setClientId] = useState('');
  const [error, setError] = useState<string | null>(null);
  const select = useRef<HTMLSelectElement>(null);
  const link = useLinkRecord();
  const sorted = [...clients].sort((a, b) => a.name.localeCompare(b.name));

  // A field error moves the focus to the field, also on a second submit of the same input.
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
    const client = clients.find((c) => c.id === clientId);
    if (!client) return invalid(s.clientRequired);
    setError(null);
    link.mutate(
      { clientId: client.id, record },
      {
        onSuccess: () => onDone(s.linked(record.name, client.name)),
        onError: (err) => {
          const status = err instanceof ApiError ? err.status : 0;
          const title = err instanceof LinkError ? err.title : undefined;
          if (status === 409) return onStale(s.alreadyLinked);
          if (status === 404 && title === 'Source record not found') return onStale(s.linkRecordGone);
          if (status === 404) return onStale(s.linkClientGone);
          invalid(status === 422 ? s.linkInvalid : s.failed);
        },
      },
    );
  };

  return (
    <Dialog
      open
      title={s.linkTitle}
      onRequestClose={close}
      footer={
        <>
          <Button variant="secondary" aria-disabled={link.isPending || undefined} onClick={close}>
            {s.cancel}
          </Button>
          <Button type="submit" form="link-record" loading={link.isPending}>
            {s.link}
          </Button>
        </>
      }
    >
      <form id="link-record" onSubmit={submit} noValidate>
        <p className="mb-3">{s.linkIntro(record.name)}</p>
        <label htmlFor="link-client" className="mb-1.5 block text-label text-text-primary">
          {s.clientSelectLabel}
        </label>
        <select
          id="link-client"
          ref={select}
          value={clientId}
          onChange={(e) => setClientId(e.target.value)}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? 'link-client-error' : undefined}
          className={`block h-9 w-full rounded-md border bg-bg-surface px-3 text-body ${
            error ? 'border-error' : 'border-border-control hover:border-border-strong'
          }`}
        >
          <option value="">{s.clientSelectPlaceholder}</option>
          {sorted.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
        {error && (
          <p id="link-client-error" role="alert" className="mt-1.5 text-caption text-error-fg">
            {error}
          </p>
        )}
      </form>
    </Dialog>
  );
}
