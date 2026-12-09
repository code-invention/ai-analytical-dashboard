import { createRoute } from '@tanstack/react-router';
import { rootRoute } from '../__root';
import { NoAccessPage } from '@/components/NoAccessPage';
import { useMe } from '@/api/me';
import { AiUsage } from '@/features/admin/ai/AiUsage';
import { AiCaps } from '@/features/admin/ai/AiCaps';
import { strings } from '@/strings';

function useAdminTenant() {
  const me = useMe();
  return me.data && 'roles' in me.data && me.data.roles.includes('admin') ? me.data.activeTenant.id : null;
}

const denied = <NoAccessPage title={strings.adminOnlyTitle} description={strings.adminOnlyBody} showSignIn={false} />;

function AiUsagePage() {
  const tenantId = useAdminTenant();
  return tenantId ? <AiUsage tenantId={tenantId} /> : denied;
}

function AiCapsPage() {
  const tenantId = useAdminTenant();
  return tenantId ? <AiCaps tenantId={tenantId} /> : denied;
}

export const aiUsageRoute = createRoute({ getParentRoute: () => rootRoute, path: '/admin/ai-usage', component: AiUsagePage });
export const aiCapsRoute = createRoute({ getParentRoute: () => rootRoute, path: '/admin/ai-caps', component: AiCapsPage });
