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
