import { createRoute } from '@tanstack/react-router';
import { rootRoute } from '../__root';
import { Client360View } from '@/features/client360/Client360View';

function ClientPage() {
  const { id } = clientRoute.useParams();
  return <Client360View clientId={id} />;
}

export const clientRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/clients/$id',
  component: ClientPage,
});
