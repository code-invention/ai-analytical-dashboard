import { createRoute } from "@tanstack/react-router";
import { rootRoute } from "../__root";
import { useDashboards } from "@/features/dashboards/api";
import { dashboardStrings as ds, strings } from "@/strings";
import { DashboardView } from "./$id";

// The prebuilt dashboard is a seeded, shared dashboard (`aiad seed-dashboards`); find it by title.
export const OVERVIEW_TITLE = "Management Overview";

function OverviewPage() {
  const list = useDashboards();
  if (list.isPending) return <p role="status">{strings.loading}</p>;
  if (list.isError) return <p role="alert">{strings.loadFailed}</p>;
  const overview = list.data.find(
    (d) => d.title === OVERVIEW_TITLE && !d.editable,
  );
  if (!overview) return <p role="status">{ds.overviewMissing}</p>;
  return <DashboardView id={overview.id} />;
}

export const overviewRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/dashboards/overview",
  component: OverviewPage,
});
