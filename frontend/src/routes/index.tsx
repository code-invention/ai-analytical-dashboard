import { createRoute } from '@tanstack/react-router';
import { rootRoute } from './__root';
import { HomePage } from '@/features/home/HomePage';

export const indexRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/',
  component: HomePage,
});
