import { createRouter, type RouterHistory } from '@tanstack/react-router';
import { rootRoute } from './routes/__root';
import { indexRoute } from './routes/index';
import { noAccessRoute } from './routes/no-access';

export function makeRouter(history?: RouterHistory) {
  return createRouter({ routeTree: rootRoute.addChildren([indexRoute, noAccessRoute]), history });
}

declare module '@tanstack/react-router' {
  interface Register {
    router: ReturnType<typeof makeRouter>;
  }
}
