import { createRouter, type RouterHistory } from '@tanstack/react-router';
import { rootRoute } from './routes/__root';
import { indexRoute } from './routes/index';
import { noAccessRoute } from './routes/no-access';
import { metricsRoute } from './routes/metrics';
import { chatRoute } from './routes/chat';
import { dashboardsRoute } from './routes/dashboards/index';
import { dashboardRoute } from './routes/dashboards/$id';
import { overviewRoute } from './routes/dashboards/overview';
import { previewRoute } from './routes/dashboards/preview';
import { clientsRoute } from './routes/clients/index';
import { clientRoute } from './routes/clients/$id';
import { mappingClientsRoute } from './routes/admin/mapping/clients';
import { mappingProjectsRoute } from './routes/admin/mapping/projects';
import { mappingPeopleRoute } from './routes/admin/mapping/people';
import { dataSourcesRoute } from './routes/admin/data-sources';
import { reviewClientsRoute } from './routes/admin/review-clients';
import { aiAdminRoute } from './routes/admin/ai';
import { riskSettingsRoute } from './routes/settings/risk';

export function makeRouter(history?: RouterHistory) {
  return createRouter({
    routeTree: rootRoute.addChildren([
      indexRoute,
      metricsRoute,
      chatRoute,
      dashboardsRoute,
      overviewRoute,
      previewRoute,
      dashboardRoute,
      clientsRoute,
      clientRoute,
      mappingClientsRoute,
      mappingProjectsRoute,
      mappingPeopleRoute,
      dataSourcesRoute,
      reviewClientsRoute,
      aiAdminRoute,
      riskSettingsRoute,
      noAccessRoute,
    ]),
    history,
  });
}

declare module '@tanstack/react-router' {
  interface Register {
    router: ReturnType<typeof makeRouter>;
  }
}
