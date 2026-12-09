import { createRoute } from '@tanstack/react-router';
import { rootRoute } from '../__root';
import { NoAccessPage } from '@/components/NoAccessPage';
import { useMe } from '@/api/me';
import { ExcludedPages } from '@/features/excluded-pages/ExcludedPages';
import { strings } from '@/strings';

// The API answers 403 to a non-Admin, so the page does not even try to load for one.
function ExcludedPagesPage() {
  const me = useMe();
  if (!me.data || !('roles' in me.data) || !me.data.roles.includes('admin'))
    return <NoAccessPage title={strings.adminOnlyTitle} description={strings.adminOnlyBody} showSignIn={false} />;
  return <ExcludedPages tenantId={me.data.activeTenant.id} />;
}

export const excludedPagesRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/admin/excluded-pages',
  component: ExcludedPagesPage,
});
