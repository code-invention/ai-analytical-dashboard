import { createRoute } from '@tanstack/react-router';
import { rootRoute } from './__root';
import { MetricsScreen } from '@/features/metrics/MetricsScreen';

export const metricsRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/metrics',
  component: MetricsScreen,
});
