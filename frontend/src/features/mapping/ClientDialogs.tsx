import { useRef, useState, type FormEvent } from 'react';
import { Button } from '@/components/ui/button';
import { Dialog } from '@/components/ui/dialog';
import { ApiError, useDeleteClient, useRenameClient, type RegistryClient } from './api';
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
