import { createRoute } from '@tanstack/react-router';
import { rootRoute } from '../__root';
import { NoAccessPage } from '@/components/NoAccessPage';
import { dataSourcesStrings } from '@/features/data-sources/strings';
import { useMe } from '@/api/me';
import type { SourceId } from '@/features/data-sources/api';
import { SIGN_IN_PROVIDER } from '@/features/data-sources/connect';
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

// A sign-in at a provider returns here with these values (the API sets them; nothing else is read from the URL).
export interface DataSourcesSearch {
  connect?: SourceId;
  step?: 1 | 2;
  oauth?: 'stopped' | 'failed';
  // The access that the new one replaced can still be active at the provider (REQ-095): the revoke call failed
  // ('failed'), or AIAD has no call that ends it ('none').
  revoke?: 'failed' | 'none';
}

export function validateDataSourcesSearch(search: Record<string, unknown>): DataSourcesSearch {
  const step = Number(search.step);
  return {
    // Only a source with a sign-in (REQ-096, REQ-097); any other value is dropped.
    connect: (Object.keys(SIGN_IN_PROVIDER) as SourceId[]).find((source) => source === search.connect),
    step: step === 1 || step === 2 ? step : undefined,
    oauth: search.oauth === 'stopped' || search.oauth === 'failed' ? search.oauth : undefined,
    revoke: search.revoke === 'failed' || search.revoke === 'none' ? search.revoke : undefined,
  };
}

export const dataSourcesRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/admin/data-sources',
  validateSearch: validateDataSourcesSearch,
  component: DataSourcesPage,
});
