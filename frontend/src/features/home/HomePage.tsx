import type { ReactNode } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from '@tanstack/react-router';
import { Database, LayoutDashboard, MessageSquare, PieChart } from 'lucide-react';
import { useMe, hasNoAccess } from '@/api/me';
import { useFreshness, type SourceFreshness } from '@/api/freshness';
import { useDashboards } from '@/features/dashboards/api';
import { useSessions } from '@/features/chat/api';
import { PageHeader } from '@/components/shell/PageHeader';
import { Card, CardHeader } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { EmptyState } from '@/components/ui/empty-state';
import { checkSkeleton } from '@/lib/skeleton';
import { strings } from '@/strings';
import { homeStrings as s } from './strings';

const DAY = 24 * 3600 * 1000;
const LIST_SIZE = 5;

// Relative under 7 days, absolute after (design system content rules).
export function relativeTime(iso: string, now = Date.now()): string {
  const diff = Math.max(0, now - new Date(iso).getTime());
  if (diff >= 7 * DAY) return new Date(iso).toLocaleDateString();
  if (diff < 60_000) return s.justNow;
  if (diff < 3600_000) return s.minutesAgo(Math.floor(diff / 60_000));
  if (diff < DAY) return s.hoursAgo(Math.floor(diff / 3600_000));
  return s.daysAgo(Math.floor(diff / DAY));
}

type StartTo = '/dashboards/overview' | '/dashboards' | '/chat';

function StartCard({ icon, title, text, to }: { icon: ReactNode; title: string; text: string; to: StartTo }) {
  return (
    <Card interactive className="relative">
      <div
        aria-hidden="true"
        className="mb-3 flex size-10 items-center justify-center rounded-md bg-bg-brand-subtle text-text-link"
      >
        {icon}
      </div>
      <h2 className="text-heading-3 text-text-primary">
        <Link to={to} className="after:absolute after:inset-0">
          {title}
        </Link>
      </h2>
      <p className="mt-1 text-body text-text-secondary">{text}</p>
    </Card>
  );
}

function sourceBadge(item: SourceFreshness) {
  if (item.status === 'not_connected' || !item.lastSuccessAt) return <Badge status="neutral">{s.never}</Badge>;
  if (item.status === 'failed') return <Badge status="error">{s.failed}</Badge>;
  if (item.status === 'stale') return <Badge status="warning">{s.stale}</Badge>;
  return <Badge status="success">{s.fresh}</Badge>;
}

function FreshnessCard() {
  const { data, isError } = useFreshness();
  const rows = Array.isArray(data) ? data : [];
  return (
    <Card>
      <CardHeader title={s.freshnessTitle} meta={s.freshnessMeta} headingLevel={2} />
      {isError ? (
        <p role="status" className="text-body text-text-secondary">
          {s.freshnessLoadFailed}
        </p>
      ) : (
        <ul className="divide-y divide-border-default">
          {rows.map((item) => (
            <li key={item.source} className="flex items-center justify-between gap-4 py-2">
              <span className="text-label text-text-primary capitalize">{item.source}</span>
              <span className="flex items-center gap-3">
                {item.lastSuccessAt && (
                  <span className="text-caption text-text-muted">{s.lastSync(relativeTime(item.lastSuccessAt))}</span>
                )}
                {sourceBadge(item)}
              </span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

interface Row {
  id: string;
  when?: string;
  link: ReactNode;
}

interface ListCardProps {
  title: string;
  viewAllLabel: string;
  viewAllTo: '/dashboards' | '/chat';
  rows: Row[] | undefined;
  failed: boolean;
  empty: { icon: ReactNode; title: string; text: string; action: string };
}

function ListCard({ title, viewAllLabel, viewAllTo, rows, failed, empty }: ListCardProps) {
  return (
    <Card>
      <CardHeader
        title={title}
        headingLevel={2}
        actions={
          <Link to={viewAllTo} aria-label={viewAllLabel} className="text-label text-text-link hover:underline">
            {s.viewAll}
          </Link>
        }
      />
      {failed ? (
        <p role="status" className="text-body text-text-secondary">
          {s.listLoadFailed}
        </p>
      ) : rows && rows.length === 0 ? (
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
        <ul className="divide-y divide-border-default">
          {(rows ?? []).map((r) => (
            <li key={r.id} className="flex items-center justify-between gap-4 py-2">
              {r.link}
              {r.when && <span className="shrink-0 text-caption text-text-muted">{r.when}</span>}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

const rowLink = 'min-w-0 truncate text-label text-text-primary hover:text-text-link hover:underline';

export function HomePage() {
  const me = useMe();
  const user = me.data && !hasNoAccess(me.data) ? me.data : null;
  const isManagement = !!user?.roles.includes('management');
  const canSeeFreshness = isManagement || !!user?.roles.includes('admin');
  const dashboards = useDashboards();
  const sessions = useSessions();
  const check = useQuery({
    queryKey: ['skeleton'],
    queryFn: checkSkeleton,
    retry: false,
  });
  const dbStatus = check.isPending ? strings.dbChecking : check.isError ? strings.dbDown : strings.dbOk;
  const firstName = user?.name?.trim().split(/\s+/)[0];

  const dashboardRows = (Array.isArray(dashboards.data) ? dashboards.data : undefined)
    ?.slice(0, LIST_SIZE)
    .map<Row>((d) => ({
      id: d.id,
      link: (
        <Link to="/dashboards/$id" params={{ id: d.id }} className={rowLink}>
          {d.title}
        </Link>
      ),
    }));
  const sessionRows = (Array.isArray(sessions.data) ? sessions.data : undefined)?.slice(0, LIST_SIZE).map<Row>((c) => ({
    id: c.id,
    when: relativeTime(c.createdAt),
    link: (
      <Link to="/chat" className={rowLink}>
        {c.title || s.untitled}
      </Link>
    ),
  }));

  return (
    <div className="mx-auto max-w-360">
      <PageHeader title={firstName ? s.welcome(firstName) : s.welcomeTo} meta={user?.activeTenant.name} />
      <section aria-label={s.startLabel} className="grid grid-cols-3 gap-4">
        {isManagement && (
          <StartCard
            icon={<PieChart className="size-5" />}
            title={s.overviewTitle}
            text={s.overviewText}
            to="/dashboards/overview"
          />
        )}
        <StartCard
          icon={<LayoutDashboard className="size-5" />}
          title={s.dashboardsTitle}
          text={s.dashboardsText}
          to="/dashboards"
        />
        <StartCard icon={<MessageSquare className="size-5" />} title={s.askTitle} text={s.askText} to="/chat" />
      </section>
      {canSeeFreshness && (
        <div className="mt-6">
          <FreshnessCard />
        </div>
      )}
      <div className="mt-6 grid grid-cols-2 gap-4">
        <ListCard
          title={s.recentDashboards}
          viewAllLabel={s.viewAllDashboards}
          viewAllTo="/dashboards"
          rows={dashboardRows}
          failed={dashboards.isError}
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
          empty={{
            icon: <MessageSquare className="size-5" />,
            title: s.noConversationsTitle,
            text: s.noConversationsText,
            action: s.noConversationsAction,
          }}
        />
      </div>
      <p role="status" className="mt-6 flex items-center gap-2 text-caption text-text-muted">
        <Database aria-hidden="true" className="size-4" />
        <span>{s.systemStatus}:</span> <span>{dbStatus}</span>
      </p>
    </div>
  );
}
