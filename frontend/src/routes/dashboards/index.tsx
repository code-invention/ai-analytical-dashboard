import { useState, type FormEvent } from 'react';
import { createRoute, Link, useNavigate } from '@tanstack/react-router';
import { LayoutDashboard, Plus } from 'lucide-react';
import { rootRoute } from '../__root';
import { PageHeader } from '@/components/shell/PageHeader';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { SkeletonCard } from '@/components/ui/skeleton';
import { Tabs } from '@/components/ui/tabs';
import { useCreateDashboard, useDashboards, type DashboardSummary } from '@/features/dashboards/api';
import { Dialog } from '@/features/dashboards/Dialog';
import { listStrings as l } from '@/features/dashboards/strings';
import { dashboardStrings as s } from '@/strings';

type TabId = 'own' | 'shared';

function DashboardCard({ d }: { d: DashboardSummary }) {
  return (
    <Card
      interactive
      className="relative flex h-full flex-col gap-3 active:bg-bg-subtle has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-focus-ring"
    >
      <h2 className="text-heading-3 text-text-primary">
        {/* The pseudo-element stretches the link over the whole card. */}
        <Link to="/dashboards/$id" params={{ id: d.id }} className="outline-hidden after:absolute after:inset-0">
          {d.title}
        </Link>
      </h2>
      {(d.prebuilt || !d.editable) && (
        <div className="flex gap-2">
          {d.prebuilt && <Badge status="info">{l.prebuilt}</Badge>}
          {!d.editable && <Badge>{s.viewOnly}</Badge>}
        </div>
      )}
    </Card>
  );
}

function CreateDialog({ onClose }: { onClose: () => void }) {
  const create = useCreateDashboard();
  const navigate = useNavigate();
  const [title, setTitle] = useState('');
  const [missing, setMissing] = useState(false);
  const error = missing ? l.titleRequired : create.isError ? l.createFailed : null;

  function submit(event: FormEvent) {
    event.preventDefault();
    const trimmed = title.trim();
    setMissing(!trimmed);
    if (!trimmed) return;
    create.mutate(trimmed, {
      onSuccess: (d) => navigate({ to: '/dashboards/$id', params: { id: d.id } }),
    });
  }

  return (
    <Dialog title={l.dialogTitle} onClose={onClose}>
      <form onSubmit={submit} noValidate className="space-y-4">
        <div>
          <label htmlFor="dashboard-title" className="text-label text-text-primary">
            {l.titleLabel}
          </label>
          <input
            id="dashboard-title"
            required
            maxLength={200}
            value={title}
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? 'dashboard-title-error' : undefined}
            onChange={(e) => {
              setTitle(e.target.value);
              setMissing(false);
            }}
            className={`mt-1 block h-9 w-full rounded-md border bg-bg-surface px-3 text-body ${
              error ? 'border-error' : 'border-border-control hover:border-border-strong'
            }`}
          />
          {error && (
            <p id="dashboard-title-error" role="alert" className="mt-1 text-caption text-error-fg">
              {error}
            </p>
          )}
        </div>
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>
            {s.cancel}
          </Button>
          <Button type="submit" loading={create.isPending}>
            {s.create}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

function DashboardsPage() {
  const list = useDashboards();
  const [tab, setTab] = useState<TabId>('own');
  const [creating, setCreating] = useState(false);

  const mine = list.data?.filter((d) => d.kind === 'own') ?? [];
  const shared = list.data?.filter((d) => d.kind === 'shared') ?? [];
  const items = tab === 'own' ? mine : shared;
  const newButton = (
    <Button onClick={() => setCreating(true)}>
      <Plus aria-hidden="true" className="size-4" />
      {l.newDashboard}
    </Button>
  );

  return (
    <>
      <PageHeader
        title={s.listTitle}
        meta={list.isSuccess ? l.count(list.data.length) : undefined}
        actions={newButton}
      />
      {list.isPending && (
        <div role="status" className="grid grid-cols-3 gap-4">
          {Array.from({ length: 6 }, (_, i) => (
            <SkeletonCard key={i} />
          ))}
        </div>
      )}
      {list.isError && (
        <ErrorState title={l.loadFailedTitle} description={l.loadFailedBody} onRetry={() => void list.refetch()} />
      )}
      {list.isSuccess && (
        <>
          <Tabs
            aria-label={l.tabsLabel}
            value={tab}
            onChange={(id) => setTab(id as TabId)}
            tabs={[
              { id: 'own', label: s.mine, count: mine.length },
              { id: 'shared', label: s.shared, count: shared.length },
            ]}
          />
          <section role="tabpanel" aria-label={tab === 'own' ? s.mine : s.shared} className="mt-6">
            {items.length === 0 ? (
              <EmptyState
                headingLevel={2}
                icon={<LayoutDashboard className="size-5" />}
                title={tab === 'own' ? l.emptyMineTitle : l.emptySharedTitle}
                description={tab === 'own' ? l.emptyMineBody : l.emptySharedBody}
                actions={tab === 'own' ? newButton : undefined}
              />
            ) : (
              <ul className="grid grid-cols-3 gap-4">
                {items.map((d) => (
                  <li key={d.id}>
                    <DashboardCard d={d} />
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
      {creating && <CreateDialog onClose={() => setCreating(false)} />}
    </>
  );
}

export const dashboardsRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/dashboards',
  component: DashboardsPage,
});
