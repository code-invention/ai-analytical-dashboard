import { createRoute } from '@tanstack/react-router';
import { rootRoute } from '../__root';
import { useDashboards } from '@/features/dashboards/api';
import { dashboardStrings as ds, strings } from '@/strings';
import { AtRiskProjects } from '@/features/risk/AtRiskProjects';
import { DashboardView } from './$id';

// The API flags the seeded dashboards (`aiad seed-dashboards`) by their system owner; the title picks the overview among them.
function OverviewPage() {
  const list = useDashboards();
  if (list.isPending) return <p role="status">{strings.loading}</p>;
  if (list.isError) return <p role="alert">{strings.loadFailed}</p>;
  const overview = list.data.find((d) => d.prebuilt && d.title === ds.overviewTitle);
  if (!overview) return <p role="status">{ds.overviewMissing}</p>;
  return (
    <>
      {/* Hours are not logged per client here, so the overview has no client filter (Tech Lead, 2026-12-15). */}
      <DashboardView id={overview.id} clientFilter={false} pageCrumbs={false} />
      <AtRiskProjects />
    </>
  );
}

export const overviewRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/dashboards/overview',
  component: OverviewPage,
});
