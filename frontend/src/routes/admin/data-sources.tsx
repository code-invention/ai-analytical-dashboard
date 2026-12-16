import { createRoute } from '@tanstack/react-router';
import { rootRoute } from '../__root';
import { NoAccessPage } from '@/components/NoAccessPage';
import { dataSourcesStrings } from '@/features/data-sources/strings';
import { useMe } from '@/api/me';
import { DataSources } from '@/features/data-sources/DataSources';

// The connector API answers 403 to a non-Admin and the upload API answers 403 to a user without the Management role,
// so each part of the page shows only to the role that can use it.
function DataSourcesPage() {
  const me = useMe();
  const roles = me.data && 'roles' in me.data ? me.data.roles : [];
  const admin = roles.includes('admin');
  const management = roles.includes('management');
  if (!me.data || !('roles' in me.data) || (!admin && !management)) {
    return <NoAccessPage title={dataSourcesStrings.noAccessTitle} description={dataSourcesStrings.noAccessBody} showSignIn={false} />;
  }
  return <DataSources tenantId={me.data.activeTenant.id} admin={admin} uploads={management} />;
}

// The Notion sign-in returns here with these values (the API sets them; nothing else is read from the URL).
export interface DataSourcesSearch {
  connect?: 'teamos';
  step?: 1 | 2;
  oauth?: 'stopped' | 'failed';
}

export function validateDataSourcesSearch(search: Record<string, unknown>): DataSourcesSearch {
  const step = Number(search.step);
  return {
    connect: search.connect === 'teamos' ? 'teamos' : undefined,
    step: step === 1 || step === 2 ? step : undefined,
    oauth: search.oauth === 'stopped' || search.oauth === 'failed' ? search.oauth : undefined,
  };
}

export const dataSourcesRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/admin/data-sources',
  validateSearch: validateDataSourcesSearch,
  component: DataSourcesPage,
});
