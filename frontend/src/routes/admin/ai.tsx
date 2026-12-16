import { createRoute } from '@tanstack/react-router';
import { rootRoute } from '../__root';
import { NoAccessPage } from '@/components/NoAccessPage';
import { useMe } from '@/api/me';
import { AiAdmin } from '@/features/admin/ai/AiAdmin';
import { strings } from '@/strings';

// The APIs answer 403 to a non-Admin, so the page does not even try to load for one.
function AiAdminPage() {
  const me = useMe();
  if (!me.data || !('roles' in me.data) || !me.data.roles.includes('admin'))
    return <NoAccessPage title={strings.adminOnlyTitle} description={strings.adminOnlyBody} showSignIn={false} />;
  return <AiAdmin tenantId={me.data.activeTenant.id} canSeeContent={me.data.roles.includes('management')} />;
}

export const aiAdminRoute = createRoute({ getParentRoute: () => rootRoute, path: '/admin/ai', component: AiAdminPage });
