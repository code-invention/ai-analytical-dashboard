import { useEffect, useState } from 'react';
import { createRoute, Link } from '@tanstack/react-router';
import { Building2, ChevronRight, Search } from 'lucide-react';
import { rootRoute } from '../__root';
import { PageHeader } from '@/components/shell/PageHeader';
import { Button } from '@/components/ui/button';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Initials } from '@/components/ui/icon-tile';
import { Skeleton } from '@/components/ui/skeleton';
import { useMe } from '@/api/me';
import { useClientList } from '@/features/client360/api';
import { clientListStrings as s } from '@/features/client360/strings';

const PAGE_SIZE = 25;
const DEBOUNCE_MS = 250;

function ClientsPage() {
  const [text, setText] = useState('');
  const [q, setQ] = useState('');
  const [page, setPage] = useState(0);
  const list = useClientList(q);
  const me = useMe();
  const isAdmin = me.data && 'roles' in me.data && me.data.roles.includes('admin');

  useEffect(() => {
    const next = text.trim();
    // An unchanged search must not reset the page: the first timer after mount would undo a click on Next.
    if (next === q) return;
    const timer = setTimeout(() => {
      setQ(next);
      setPage(0);
    }, DEBOUNCE_MS);
    return () => clearTimeout(timer);
  }, [text, q]);

  const rows = list.data ?? [];
  const pages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
  // The list can shrink without a new search (tenant switch, refetch): keep the page in range.
  const current = Math.min(page, pages - 1);
  const start = current * PAGE_SIZE;
  const visible = rows.slice(start, start + PAGE_SIZE);

  return (
    <>
      <PageHeader title={s.title} meta={list.isSuccess ? s.count(rows.length) : undefined} />
      <div className="mb-4 flex items-center gap-3">
        <div className="relative w-80">
          <Search
            aria-hidden="true"
            className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-text-muted"
            strokeWidth={1.75}
          />
          <input
            type="search"
            aria-label={s.searchLabel}
            placeholder={s.searchPlaceholder}
            value={text}
            maxLength={200}
            onChange={(e) => setText(e.target.value)}
            className="block h-9 w-full rounded-md border border-border-control bg-bg-surface pl-9 pr-3 text-body shadow-xs hover:border-border-strong"
          />
        </div>
      </div>
      {list.isPending && (
        <div role="status" aria-busy="true" className="overflow-hidden rounded-lg border border-border-default bg-bg-surface shadow-card">
          <span className="sr-only">Loading…</span>
          {Array.from({ length: 6 }, (_, i) => (
            <div key={i} className="flex h-14 items-center gap-3 border-b border-border-subtle px-5 last:border-b-0">
              <Skeleton className="size-8 shrink-0" />
              <Skeleton className="h-4 w-56" />
            </div>
          ))}
        </div>
      )}
      {list.isError && (
        <ErrorState title={s.loadFailedTitle} description={s.loadFailedBody} onRetry={() => void list.refetch()} />
      )}
      {list.isSuccess && rows.length === 0 && (
        <EmptyState
          headingLevel={2}
          icon={<Building2 className="size-5" />}
          title={q ? s.noMatchTitle : s.emptyTitle}
          description={q ? s.noMatchBody : isAdmin ? s.emptyBodyAdmin : s.emptyBody}
          actions={
            !q &&
            isAdmin && (
              <Button asChild variant="secondary">
                <Link to="/admin/data-sources">{s.emptyLinkAdmin}</Link>
              </Button>
            )
          }
        />
      )}
      {list.isSuccess && rows.length > 0 && (
        <div className="overflow-hidden rounded-lg border border-border-default bg-bg-surface shadow-card">
          <table className="w-full text-left text-body">
            <caption className="sr-only">{s.tableCaption}</caption>
            <thead>
              <tr className="bg-bg-subtle">
                <th scope="col" className="h-9.5 px-5 font-mono text-overline uppercase text-text-muted">
                  {s.columnClient}
                </th>
              </tr>
            </thead>
            <tbody>
              {visible.map((c) => (
                // The link covers the row, so the whole row opens the client.
                <tr key={c.id} className="group relative border-t border-border-subtle transition-colors hover:bg-bg-subtle">
                  <td className="h-14 px-5">
                    <span className="flex items-center gap-3">
                      <Initials name={c.name} shape="square" />
                      <Link
                        to="/clients/$id"
                        params={{ id: c.id }}
                        className="rounded-xs text-label text-text-primary after:absolute after:inset-0 group-hover:text-info-fg"
                      >
                        {c.name}
                      </Link>
                      <ChevronRight
                        aria-hidden="true"
                        className="ml-auto size-4 text-text-muted transition-transform group-hover:translate-x-0.5 group-hover:text-text-primary"
                        strokeWidth={1.75}
                      />
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {rows.length > PAGE_SIZE && (
            <nav
              aria-label={s.paginationLabel}
              className="flex items-center justify-between border-t border-border-subtle bg-bg-subtle px-5 py-3"
            >
              <span className="text-caption text-text-muted">
                {s.range(start + 1, start + visible.length, rows.length)}
              </span>
              <div className="flex gap-2">
                <Button variant="secondary" size="sm" disabled={current === 0} onClick={() => setPage(current - 1)}>
                  {s.previous}
                </Button>
                <Button variant="secondary" size="sm" disabled={current >= pages - 1} onClick={() => setPage(current + 1)}>
                  {s.next}
                </Button>
              </div>
            </nav>
          )}
        </div>
      )}
    </>
  );
}

export const clientsRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/clients',
  component: ClientsPage,
});
