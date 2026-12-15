import { createRouter, type RouterHistory } from '@tanstack/react-router';
import { rootRoute } from './routes/__root';
import { indexRoute } from './routes/index';
import { noAccessRoute } from './routes/no-access';
import { metricsRoute } from './routes/metrics';
import { uploadsRoute } from './routes/uploads';
import { chatRoute } from './routes/chat';
import { dashboardsRoute } from './routes/dashboards/index';
import { dashboardRoute } from './routes/dashboards/$id';
import { capacityRoute } from './routes/dashboards/capacity';
import { overviewRoute } from './routes/dashboards/overview';
import { clientsRoute } from './routes/clients/index';
import { clientRoute } from './routes/clients/$id';
import { mappingClientsRoute } from './routes/admin/mapping/clients';
import { mappingProjectsRoute } from './routes/admin/mapping/projects';
import { mappingPeopleRoute } from './routes/admin/mapping/people';
import { dataSourcesRoute } from './routes/admin/data-sources';
import { reviewClientsRoute } from './routes/admin/review-clients';
import { excludedPagesRoute } from './routes/admin/excluded-pages';
import { auditRoute } from './routes/admin/audit';
import { riskSettingsRoute } from './routes/settings/risk';
import { aiUsageRoute, aiCapsRoute } from './routes/admin/ai-usage';
import { onboardingRoute } from './routes/admin/onboarding';

export function makeRouter(history?: RouterHistory) {
  return createRouter({
    routeTree: rootRoute.addChildren([
      indexRoute,
      metricsRoute,
      uploadsRoute,
      chatRoute,
      dashboardsRoute,
      overviewRoute,
      capacityRoute,
      dashboardRoute,
      clientsRoute,
      clientRoute,
      mappingClientsRoute,
      mappingProjectsRoute,
      mappingPeopleRoute,
      dataSourcesRoute,
      reviewClientsRoute,
      excludedPagesRoute,
      auditRoute,
      aiUsageRoute,
      aiCapsRoute,
      riskSettingsRoute,
      onboardingRoute,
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
