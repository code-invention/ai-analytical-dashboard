import { createRoute } from '@tanstack/react-router';
import { rootRoute } from '../__root';
import { NoAccessPage } from '@/components/NoAccessPage';
import { strings } from '@/strings';
import { useMe } from '@/api/me';
import { DataSources } from '@/features/data-sources/DataSources';

// The API answers 403 to a non-Admin, so the page does not even try to load for one.
function DataSourcesPage() {
  const me = useMe();
  if (!me.data || !('roles' in me.data) || !me.data.roles.includes('admin')) return <NoAccessPage title={strings.adminOnlyTitle} description={strings.adminOnlyBody} showSignIn={false} />;
  return <DataSources tenantId={me.data.activeTenant.id} />;
}

export const dataSourcesRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/admin/data-sources',
  component: DataSourcesPage,
});
