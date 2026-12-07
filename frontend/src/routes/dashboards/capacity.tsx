import { createRoute } from '@tanstack/react-router';
import { rootRoute } from '../__root';
import { useDashboards } from '@/features/dashboards/api';
import { dashboardStrings as ds, strings } from '@/strings';
import { DashboardView } from './$id';

// Same rule as the overview: the seeded dashboard is the one the system owns, found by flag and title.
function CapacityPage() {
  const list = useDashboards();
  if (list.isPending) return <p role="status">{strings.loading}</p>;
  if (list.isError) return <p role="alert">{strings.loadFailed}</p>;
  const capacity = list.data.find((d) => d.prebuilt && d.title === ds.capacityTitle);
  if (!capacity) return <p role="status">{ds.capacityMissing}</p>;
  return <DashboardView id={capacity.id} />;
}

export const capacityRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/dashboards/capacity',
  component: CapacityPage,
});
