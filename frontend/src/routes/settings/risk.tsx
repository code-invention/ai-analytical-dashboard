import { createRoute } from '@tanstack/react-router';
import { rootRoute } from '../__root';
import { NoAccessPage } from '@/components/NoAccessPage';
import { useMe } from '@/api/me';
import { RiskSettings } from '@/features/risk/RiskSettings';
import { riskStrings } from '@/features/risk/strings';

// The thresholds API is Management only.
function RiskSettingsPage() {
  const me = useMe();
  const allowed = me.data && 'roles' in me.data && me.data.roles.includes('management');
  return allowed ? (
    <RiskSettings />
  ) : (
    <NoAccessPage title={riskStrings.managementOnlyTitle} description={riskStrings.managementOnlyBody} showSignIn={false} />
  );
}

export const riskSettingsRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/settings/risk',
  component: RiskSettingsPage,
});
