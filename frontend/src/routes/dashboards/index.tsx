import { useState } from 'react';
import { createRoute, Link } from '@tanstack/react-router';
import { ArrowRight, Eye, LayoutDashboard, Pencil, Plus } from 'lucide-react';
import { rootRoute } from '../__root';
import { PageHeader } from '@/components/shell/PageHeader';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { IconTile, toneFor, toneSolidClasses } from '@/components/ui/icon-tile';
import { Skeleton } from '@/components/ui/skeleton';
import { Tabs } from '@/components/ui/tabs';
import { useDashboards, type DashboardSummary } from '@/features/dashboards/api';
import { CATALOG_SOURCES, logoSource } from '@/features/dashboards/catalog';
import { NewDashboardDialog } from '@/features/dashboards/NewDashboardDialog';
import { catalogStrings as cs, listStrings as l } from '@/features/dashboards/strings';
import { SourceLogo } from '@/features/data-sources/SourceLogo';
import { dashboardStrings as s } from '@/strings';

type TabId = 'own' | 'shared';

// The heights of the bars in the card picture. The picture is decoration: it shows no data of the dashboard.
const PICTURE_BARS = [
  ['h-5', 'h-9', 'h-7', 'h-12', 'h-8', 'h-14', 'h-10'],
  ['h-12', 'h-7', 'h-10', 'h-5', 'h-14', 'h-9', 'h-11'],
  ['h-8', 'h-11', 'h-14', 'h-9', 'h-12', 'h-6', 'h-10'],
];

// A small picture of a dashboard: two figure tiles and a bar chart, in the colour of the dashboard.
function CardPicture({ title }: { title: string }) {
  const solid = toneSolidClasses[toneFor(title)];
  const bars = PICTURE_BARS[title.length % PICTURE_BARS.length] ?? [];
  return (
    <div aria-hidden="true" className="flex h-28 gap-3 border-b border-border-subtle bg-bg-subtle p-4">
      <div className="flex w-20 flex-col gap-2">
        {[0, 1].map((i) => (
          <div key={i} className="flex flex-1 flex-col justify-center gap-1.5 rounded-sm border border-border-default bg-bg-surface px-2">
            <span className="h-1 w-6 rounded-full bg-border-strong" />
            <span className={`h-1.5 w-10 rounded-full ${i === 0 ? solid : 'bg-text-disabled'}`} />
          </div>
        ))}
      </div>
      <div className="flex flex-1 items-end gap-1.5 rounded-sm border border-border-default bg-bg-surface px-3 pt-3">
        {bars.map((height, i) => (
          <span key={i} className={`flex-1 rounded-t-xs ${height} ${solid} ${i % 3 === 2 ? '' : 'opacity-35'}`} />
        ))}
      </div>
    </div>
  );
}

function DashboardCard({ d }: { d: DashboardSummary }) {
  return (
    <Card
      interactive
      className="group relative flex h-full flex-col overflow-hidden p-0 active:bg-bg-subtle has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-focus-ring"
    >
      <CardPicture title={d.title} />
      <div className="flex flex-1 flex-col gap-3 p-5">
        <h2 className="text-heading-3 text-text-primary">
          {/* The pseudo-element stretches the link over the whole card. */}
          <Link to="/dashboards/$id" params={{ id: d.id }} className="outline-hidden after:absolute after:inset-0">
            {d.title}
          </Link>
        </h2>
        <div className="mt-auto flex items-center justify-between gap-2">
          {d.editable ? (
            <Badge kind="tag" className="gap-1.5">
              <Pencil aria-hidden="true" className="size-3" strokeWidth={2} />
              {l.editable}
            </Badge>
          ) : (
            <Badge kind="tag" className="gap-1.5">
              <Eye aria-hidden="true" className="size-3" strokeWidth={2} />
              {s.viewOnly}
            </Badge>
          )}
          <ArrowRight
            aria-hidden="true"
            className="size-4 text-text-disabled transition-[color,transform] group-hover:translate-x-1 group-hover:text-text-link"
            strokeWidth={1.75}
          />
        </div>
      </div>
    </Card>
  );
}

// The dashboard of a connected app has the name of its app (backend `dashboards/prebuilt`).
const appOf = (title: string) => CATALOG_SOURCES.find((source) => cs.sources[source] === title);

function AppCard({ d }: { d: DashboardSummary }) {
  const source = appOf(d.title);
  return (
    <Card
      compact
      interactive
      className="group relative flex h-full items-center gap-3 active:bg-bg-subtle has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-focus-ring"
    >
      {source ? (
        <SourceLogo source={logoSource(source)} />
      ) : (
        <IconTile tone="neutral" size="lg">
          <LayoutDashboard strokeWidth={1.75} />
        </IconTile>
      )}
      <div className="min-w-0 flex-1">
        <h3 className="truncate text-label text-text-primary">
          <Link to="/dashboards/$id" params={{ id: d.id }} className="outline-hidden after:absolute after:inset-0">
            {d.title}
          </Link>
        </h3>
        <p className="mt-0.5 text-caption text-text-secondary">{l.appHint}</p>
      </div>
      <ArrowRight
        aria-hidden="true"
        className="size-4 shrink-0 text-text-disabled transition-[color,transform] group-hover:translate-x-1 group-hover:text-text-link"
        strokeWidth={1.75}
      />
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
  // The dashboards of the connected apps. The Management Overview is not one of them.
  const apps = list.data?.filter((d) => d.prebuilt && d.title !== s.overviewTitle) ?? [];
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
        meta={list.isSuccess ? l.count(mine.length + shared.length + apps.length) : undefined}
        actions={newButton}
      />
      {list.isPending && (
        <div role="status" aria-busy="true" className="grid grid-cols-3 gap-5">
          <span className="sr-only">{l.loading}</span>
          {Array.from({ length: 6 }, (_, i) => (
            <div key={i} className="overflow-hidden rounded-lg border border-border-default bg-bg-surface shadow-card">
              <Skeleton className="h-28 rounded-none" />
              <div className="flex flex-col gap-3 p-5">
                <Skeleton className="h-5 w-2/3" />
                <Skeleton className="h-4 w-1/4" />
              </div>
            </div>
          ))}
        </div>
      )}
      {list.isError && (
        <ErrorState title={l.loadFailedTitle} description={l.loadFailedBody} onRetry={() => void list.refetch()} />
      )}
      {list.isSuccess && (
        <>
          {apps.length > 0 && (
            <section aria-labelledby="app-dashboards-title" className="mb-8">
              <h2 id="app-dashboards-title" className="text-heading-3 text-text-primary">
                {l.appsTitle}
              </h2>
              <p className="mt-1 text-body text-text-secondary">{l.appsBody}</p>
              <ul className="mt-4 grid grid-cols-5 gap-4">
                {apps.map((d) => (
                  <li key={d.id}>
                    <AppCard d={d} />
                  </li>
                ))}
              </ul>
            </section>
          )}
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
              <ul className="grid grid-cols-3 gap-5">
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
