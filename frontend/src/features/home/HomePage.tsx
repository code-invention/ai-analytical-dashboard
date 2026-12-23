import type { ReactNode } from 'react';
import { Link } from '@tanstack/react-router';
import { ArrowRight, ChevronRight, LayoutDashboard, MessageSquare, PieChart, type LucideIcon } from 'lucide-react';
import { useMe, hasNoAccess } from '@/api/me';
import { useDashboards } from '@/features/dashboards/api';
import { useSessions } from '@/features/chat/api';
import { PageHeader } from '@/components/shell/PageHeader';
import { Badge } from '@/components/ui/badge';
import { Card, CardHeader } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { EmptyState } from '@/components/ui/empty-state';
import { IconTile, type Tone } from '@/components/ui/icon-tile';
import { Skeleton } from '@/components/ui/skeleton';
import { homeStrings as s } from './strings';

const LIST_SIZE = 5;

type StartTo = '/dashboards/overview' | '/dashboards' | '/chat';

const today = new Intl.DateTimeFormat('en-GB', { weekday: 'long', day: 'numeric', month: 'long' });
const shortDay = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short' });

// The heights of the bars in the picture of the overview card: decoration, not data.
const PICTURE_BARS = ['h-10', 'h-16', 'h-12', 'h-24', 'h-20', 'h-32', 'h-28', 'h-40'];

// The first stop of a Management user: an ink card with the brand glow. The whole card is the link.
function OverviewCard() {
  return (
    <div className="group relative flex min-h-56 flex-col overflow-hidden rounded-xl bg-ink-glow p-7 shadow-lift">
      <IconTile tone="solid" size="lg">
        <PieChart strokeWidth={1.75} />
      </IconTile>
      <h2 className="mt-5 text-heading-2 text-nav-strong">
        <Link to="/dashboards/overview" className="rounded-xs after:absolute after:inset-0">
          {s.overviewTitle}
        </Link>
      </h2>
      <p className="mt-1 max-w-sm text-body-lg text-nav-text">{s.overviewText}</p>
      <span aria-hidden="true" className="mt-auto flex items-center gap-1.5 pt-5 text-label text-nav-strong">
        {s.open}
        <ArrowRight className="size-4 transition-transform group-hover:translate-x-1" strokeWidth={1.75} />
      </span>
      <div aria-hidden="true" className="pointer-events-none absolute bottom-0 right-8 flex items-end gap-2">
        {PICTURE_BARS.map((height, i) => (
          <span
            key={height}
            className={`w-5 rounded-t-xs ${height} ${i === PICTURE_BARS.length - 1 ? 'bg-brand-500' : 'bg-brand-500/30'}`}
          />
        ))}
      </div>
    </div>
  );
}

function StartCard({ icon: Icon, tone, title, text, to }: { icon: LucideIcon; tone: Tone; title: string; text: string; to: StartTo }) {
  return (
    <Card interactive className="group relative flex flex-1 items-center gap-4">
      <IconTile tone={tone} size="lg">
        <Icon strokeWidth={1.75} />
      </IconTile>
      <div className="min-w-0 flex-1">
        <h2 className="text-heading-3 text-text-primary">
          <Link to={to} className="rounded-xs after:absolute after:inset-0">
            {title}
          </Link>
        </h2>
        <p className="mt-0.5 text-body text-text-secondary">{text}</p>
      </div>
      <ArrowRight
        aria-hidden="true"
        className="size-4 shrink-0 text-text-disabled transition-[color,transform] group-hover:translate-x-1 group-hover:text-text-link"
        strokeWidth={1.75}
      />
    </Card>
  );
}

interface Row {
  id: string;
  content: ReactNode;
}

interface ListCardProps {
  title: string;
  viewAllLabel: string;
  viewAllTo: '/dashboards' | '/chat';
  rows: Row[] | undefined;
  failed: boolean;
  pending: boolean;
  empty: { icon: ReactNode; title: string; text: string; action: string };
}

function ListCard({ title, viewAllLabel, viewAllTo, rows, failed, pending, empty }: ListCardProps) {
  return (
    <Card className="flex flex-col">
      <CardHeader
        title={title}
        headingLevel={2}
        actions={
          <Link
            to={viewAllTo}
            aria-label={viewAllLabel}
            className="inline-flex items-center gap-1 rounded-xs text-label text-text-link hover:underline"
          >
            {s.viewAll}
            <ArrowRight aria-hidden="true" className="size-3.5" strokeWidth={2} />
          </Link>
        }
      />
      {failed ? (
        <p role="status" className="text-body text-text-secondary">
          {s.listLoadFailed}
        </p>
      ) : pending ? (
        <div role="status" className="flex flex-col gap-3 py-1">
          <span className="sr-only">{s.loading}</span>
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-8 w-full" />
          ))}
        </div>
      ) : !rows || rows.length === 0 ? (
        <EmptyState
          compact
          icon={empty.icon}
          title={empty.title}
          description={empty.text}
          actions={
            <Button asChild variant="secondary" size="sm">
              <Link to={viewAllTo}>{empty.action}</Link>
            </Button>
          }
        />
      ) : (
        <ul className="-mx-2 flex flex-col">
          {rows.map((r) => (
            <li
              key={r.id}
              className="group relative flex h-11 items-center gap-3 rounded-md px-2 transition-colors hover:bg-bg-subtle"
            >
              {r.content}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

// Only Management may call these endpoints, so the hooks live here and not in HomePage.
function RecentCards() {
  const dashboards = useDashboards();
  const sessions = useSessions();
  // The dashboards of the user and of colleagues come first: the ready dashboards of the apps must not push them out.
  const boards = [...(Array.isArray(dashboards.data) ? dashboards.data : [])].sort((a, b) => Number(a.prebuilt) - Number(b.prebuilt));
  const dashboardRows = boards.slice(0, LIST_SIZE).map<Row>((d) => ({
    id: d.id,
    content: (
      <>
        <IconTile tone={d.prebuilt ? 'brand' : 'neutral'} size="sm">
          {d.prebuilt ? <PieChart strokeWidth={1.75} /> : <LayoutDashboard strokeWidth={1.75} />}
        </IconTile>
        <Link
          to="/dashboards/$id"
          params={{ id: d.id }}
          className="min-w-0 flex-1 truncate rounded-xs text-label text-text-primary after:absolute after:inset-0 group-hover:text-text-link"
        >
          {d.title}
        </Link>
        {d.kind === 'shared' && !d.prebuilt && <Badge kind="tag">{s.shared}</Badge>}
        <ChevronRight aria-hidden="true" className="size-4 shrink-0 text-text-disabled group-hover:text-text-link" strokeWidth={1.75} />
      </>
    ),
  }));
  // Plain text: the chat page has no deep link to one conversation yet.
  const sessionRows = (Array.isArray(sessions.data) ? sessions.data : []).slice(0, LIST_SIZE).map<Row>((c) => {
    const started = Date.parse(c.createdAt);
    return {
      id: c.id,
      content: (
        <>
          <IconTile tone="neutral" size="sm">
            <MessageSquare strokeWidth={1.75} />
          </IconTile>
          <span className="min-w-0 flex-1 truncate text-label text-text-primary">{c.title || s.untitled}</span>
          {!Number.isNaN(started) && (
            <span className="shrink-0 font-mono text-caption text-text-muted">{shortDay.format(started)}</span>
          )}
        </>
      ),
    };
  });
  return (
    <div className="mt-5 grid grid-cols-2 gap-5">
      <ListCard
        title={s.recentDashboards}
        viewAllLabel={s.viewAllDashboards}
        viewAllTo="/dashboards"
        rows={dashboardRows}
        failed={dashboards.isError}
        pending={dashboards.isPending}
        empty={{
          icon: <LayoutDashboard className="size-5" />,
          title: s.noDashboardsTitle,
          text: s.noDashboardsText,
          action: s.noDashboardsAction,
        }}
      />
      <ListCard
        title={s.recentConversations}
        viewAllLabel={s.viewAllConversations}
        viewAllTo="/chat"
        rows={sessionRows}
        failed={sessions.isError}
        pending={sessions.isPending}
        empty={{
          icon: <MessageSquare className="size-5" />,
          title: s.noConversationsTitle,
          text: s.noConversationsText,
          action: s.noConversationsAction,
        }}
      />
    </div>
  );
}

export function HomePage() {
  const me = useMe();
  const user = me.data && !hasNoAccess(me.data) ? me.data : null;
  const isManagement = !!user?.roles.includes('management');
  const firstName = user?.name?.trim().split(/\s+/)[0];

  return (
    <div className="mx-auto max-w-360">
      <PageHeader
        title={firstName ? s.welcome(firstName) : s.welcomeTo}
        meta={
          user && (
            <span className="flex items-center gap-2">
              {user.activeTenant.name}
              <span aria-hidden="true" className="size-1 rounded-full bg-border-strong" />
              <span className="text-text-muted">{today.format(new Date())}</span>
            </span>
          )
        }
      />
      <section aria-label={s.startLabel} className={isManagement ? 'grid grid-cols-5 gap-5' : 'flex gap-5'}>
        {isManagement && (
          <div className="col-span-3">
            <OverviewCard />
          </div>
        )}
        <div className={isManagement ? 'col-span-2 flex flex-col gap-5' : 'contents'}>
          <StartCard icon={LayoutDashboard} tone="teal" title={s.dashboardsTitle} text={s.dashboardsText} to="/dashboards" />
          <StartCard icon={MessageSquare} tone="violet" title={s.askTitle} text={s.askText} to="/chat" />
        </div>
      </section>
      {isManagement && <RecentCards />}
    </div>
  );
}
