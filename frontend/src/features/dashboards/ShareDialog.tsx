import { useState, type FormEvent } from 'react';
import { Button } from '@/components/ui/button';
import { dashboardStrings as s } from '@/strings';
import { useShareDashboard } from './api';
import { Dialog, dialogFooter } from './Dialog';

export function ShareDialog({ dashboardId, onClose }: { dashboardId: string; onClose: () => void }) {
  const share = useShareDashboard(dashboardId);
  const [text, setText] = useState('');

  function submit(event: FormEvent) {
    event.preventDefault();
    const ids = text
      .split(',')
      .map((id) => id.trim())
      .filter(Boolean);
    if (ids.length) share.mutate(ids);
  }

  return (
    <Dialog title={s.shareTitle} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <p className="text-body text-text-secondary">{s.shareBody}</p>
        <div>
          <label htmlFor="share-ids" className="text-label text-text-primary">
            {s.userIdsLabel}
          </label>
          <input
            id="share-ids"
            required
            aria-describedby="share-ids-hint"
            value={text}
            onChange={(e) => setText(e.target.value)}
            className="mt-1 block h-9 w-full rounded-md border border-border-control bg-bg-surface px-3 font-mono shadow-xs hover:border-border-strong"
          />
          <p id="share-ids-hint" className="mt-1 text-caption text-text-muted">
            {s.userIdsHint}
          </p>
        </div>
        <p role="status">{share.isSuccess ? s.shareDone : ''}</p>
        {share.isError && (
          <p role="alert" className="text-error-fg">
            {s.shareFailed}
          </p>
        )}
        <div className={dialogFooter}>
          <Button type="button" variant="outline" onClick={onClose}>
            {s.cancel}
          </Button>
          <Button type="submit" disabled={share.isPending}>
            {s.shareConfirm}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
