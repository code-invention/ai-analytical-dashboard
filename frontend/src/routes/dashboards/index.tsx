import { useState } from 'react';
import { createRoute, Link } from '@tanstack/react-router';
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
import { useDashboards, type DashboardSummary } from '@/features/dashboards/api';
import { NewDashboardDialog } from '@/features/dashboards/NewDashboardDialog';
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
      {!d.editable && (
        <div className="flex gap-2">
          <Badge>{s.viewOnly}</Badge>
        </div>
      )}
    </Card>
  );
}

function DashboardsPage() {
  const list = useDashboards();
  const [tab, setTab] = useState<TabId>('own');
  const [creating, setCreating] = useState(false);

  const mine = list.data?.filter((d) => d.kind === 'own') ?? [];
  // The system dashboard has its own menu item, so this list holds only what a colleague shared.
  const shared = list.data?.filter((d) => d.kind === 'shared' && !d.prebuilt) ?? [];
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
        meta={list.isSuccess ? l.count(mine.length + shared.length) : undefined}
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
      {creating && <NewDashboardDialog onClose={() => setCreating(false)} />}
    </>
  );
}

export const dashboardsRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/dashboards',
  component: DashboardsPage,
});
