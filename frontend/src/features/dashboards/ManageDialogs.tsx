import { useState, type FormEvent, type ReactNode } from 'react';
import { useNavigate } from '@tanstack/react-router';
import { useQueryClient } from '@tanstack/react-query';
import { Button } from '@/components/ui/button';
import { dashboardStrings as s } from '@/strings';
import { useDeleteDashboard, useRemoveWidget, useRenameDashboard, type DashboardWidget } from './api';
import { Dialog } from './Dialog';
import { listStrings as l, manageStrings as ms } from './strings';

interface Props {
  dashboardId: string;
  title: string;
  onClose: () => void;
}

export function RenameDashboardDialog({ dashboardId, title, onClose }: Props) {
  const rename = useRenameDashboard(dashboardId);
  const [text, setText] = useState(title);
  const [missing, setMissing] = useState(false);
  const error = missing ? l.titleRequired : rename.isError ? ms.renameFailed : null;

  function submit(event: FormEvent) {
    event.preventDefault();
    const trimmed = text.trim();
    setMissing(!trimmed);
    if (!trimmed) return;
    if (trimmed === title) return onClose();
    rename.mutate(trimmed, { onSuccess: onClose });
  }

  return (
    <Dialog title={ms.renameTitle} onClose={onClose}>
      <form onSubmit={submit} noValidate className="space-y-4">
        <div>
          <label htmlFor="rename-title" className="text-label text-text-primary">
            {l.titleLabel}
          </label>
          <input
            id="rename-title"
            required
            maxLength={200}
            value={text}
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? 'rename-title-error' : undefined}
            onChange={(e) => {
              setText(e.target.value);
              setMissing(false);
            }}
            className={`mt-1 block h-9 w-full rounded-md border bg-bg-surface px-3 text-body ${
              error ? 'border-error' : 'border-border-control hover:border-border-strong'
            }`}
          />
          {error && (
            <p id="rename-title-error" role="alert" className="mt-1 text-caption text-error-fg">
              {error}
            </p>
          )}
        </div>
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>
            {s.cancel}
          </Button>
          <Button type="submit" loading={rename.isPending}>
            {ms.renameConfirm}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

// A confirmation: the first focus is Cancel, so Enter on a new dialog deletes nothing.
function Confirm(props: {
  title: string;
  body: string;
  confirm: string;
  error: ReactNode;
  pending: boolean;
  onConfirm: () => void;
  onClose: () => void;
}) {
  return (
    <Dialog title={props.title} onClose={props.onClose}>
      <div className="space-y-4">
        <p className="text-body text-text-secondary">{props.body}</p>
        {props.error && (
          <p role="alert" className="text-error-fg">
            {props.error}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={props.onClose}>
            {s.cancel}
          </Button>
          <Button type="button" variant="danger" loading={props.pending} onClick={props.onConfirm}>
            {props.confirm}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}

export function DeleteDashboardDialog({ dashboardId, title, onClose }: Props) {
  const remove = useDeleteDashboard(dashboardId);
  const navigate = useNavigate();
  return (
    <Confirm
      title={ms.deleteTitle}
      body={ms.deleteBody(title)}
      confirm={ms.deleteConfirm}
      error={remove.isError && ms.deleteFailed}
      pending={remove.isPending}
      onConfirm={() => remove.mutate(undefined, { onSuccess: () => navigate({ to: '/dashboards' }) })}
      onClose={onClose}
    />
  );
}

export function RemoveWidgetDialog(props: { dashboardId: string; widget: DashboardWidget; onClose: () => void }) {
  const remove = useRemoveWidget(props.dashboardId);
  const client = useQueryClient();
  return (
    <Confirm
      title={ms.removeTitle}
      body={ms.removeBody(props.widget.spec.title)}
      confirm={ms.removeConfirm}
      error={remove.isError && ms.removeFailed}
      pending={remove.isPending}
      onConfirm={() =>
        remove.mutate(props.widget.id, {
          onSuccess: async () => {
            // Close after the dashboard has loaded again, so the widget is gone when the dialog is.
            await client.refetchQueries({ queryKey: ['dashboards', props.dashboardId], exact: true });
            props.onClose();
          },
        })
      }
      onClose={props.onClose}
    />
  );
}
