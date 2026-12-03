import { useState, type FormEvent } from 'react';
import { createRoute, Link, useNavigate } from '@tanstack/react-router';
import { rootRoute } from '../__root';
import { Button } from '@/components/ui/button';
import { useCreateDashboard, useDashboards, type DashboardSummary } from '@/features/dashboards/api';
import { dashboardStrings as s, strings } from '@/strings';

function Section({ title, items, empty }: { title: string; items: DashboardSummary[]; empty: string }) {
  return (
    <section aria-label={title} className="mt-8">
      <h2 className="mb-3 text-heading-2">{title}</h2>
      {items.length === 0 ? (
        <p>{empty}</p>
      ) : (
        <ul className="space-y-2">
          {items.map((d) => (
            <li
              key={d.id}
              className="flex items-center gap-3 rounded-lg border border-border-default bg-bg-surface p-4"
            >
              <Link
                to="/dashboards/$id"
                params={{ id: d.id }}
                className="text-text-link underline-offset-4 hover:underline"
              >
                {d.title}
              </Link>
              {!d.editable && <span className="text-caption text-text-muted">{s.viewOnly}</span>}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function DashboardsPage() {
  const list = useDashboards();
  const create = useCreateDashboard();
  const navigate = useNavigate();
  const [title, setTitle] = useState('');

  function submit(event: FormEvent) {
    event.preventDefault();
    create.mutate(title.trim(), {
      onSuccess: (d) => navigate({ to: '/dashboards/$id', params: { id: d.id } }),
    });
  }

  return (
    <>
      <h1 className="mb-6 text-heading-1">{s.listTitle}</h1>
      <form onSubmit={submit} className="flex items-end gap-3">
        <label className="block">
          {s.newLabel}
          <input
            required
            maxLength={200}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="mt-1 block h-9 w-72 rounded-md border border-border-control bg-bg-surface px-3"
          />
        </label>
        <Button type="submit" disabled={create.isPending}>
          {s.create}
        </Button>
      </form>
      {create.isError && (
        <p role="alert" className="mt-2 text-error-fg">
          {s.createFailed}
        </p>
      )}
      {list.isPending && <p role="status">{strings.loading}</p>}
      {list.isError && <p role="alert">{s.loadFailed}</p>}
      {list.isSuccess && (
        <>
          <Section title={s.mine} items={list.data.filter((d) => d.kind === 'own')} empty={s.noneMine} />
          <Section title={s.shared} items={list.data.filter((d) => d.kind === 'shared')} empty={s.noneShared} />
        </>
      )}
    </>
  );
}

export const dashboardsRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/dashboards',
  component: DashboardsPage,
});
