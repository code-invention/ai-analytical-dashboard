import { createRoute } from '@tanstack/react-router';
import { rootRoute } from '../__root';
import { NoAccessPage } from '@/components/NoAccessPage';
import { useMe } from '@/api/me';
import { AuditLog } from '@/features/admin/ai/AuditLog';
import { strings } from '@/strings';

// The API answers 403 to a non-Admin, so the page does not even try to load for one.
function AuditPage() {
  const me = useMe();
  if (!me.data || !('roles' in me.data) || !me.data.roles.includes('admin'))
    return <NoAccessPage title={strings.adminOnlyTitle} description={strings.adminOnlyBody} showSignIn={false} />;
  return <AuditLog tenantId={me.data.activeTenant.id} canSeeContent={me.data.roles.includes('management')} />;
}

export const auditRoute = createRoute({ getParentRoute: () => rootRoute, path: '/admin/audit', component: AuditPage });
