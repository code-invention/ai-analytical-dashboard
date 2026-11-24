import { createRoute } from '@tanstack/react-router';
import { rootRoute } from './__root';
import { NoAccessPage } from '@/components/NoAccessPage';

// The root gate renders the page itself; the route only gives it a URL.
export const noAccessRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/no-access',
  component: NoAccessPage,
});
