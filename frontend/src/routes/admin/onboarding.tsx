import { createRoute } from '@tanstack/react-router';
import { rootRoute } from '../__root';
import { NoAccessPage } from '@/components/NoAccessPage';
import { strings } from '@/strings';
import { useMe } from '@/api/me';
import { Onboarding } from '@/features/onboarding/Onboarding';

// The API answers 403 to a non-Admin, so the page does not even try to load for one.
function OnboardingPage() {
  const me = useMe();
  if (!me.data || !('roles' in me.data) || !me.data.roles.includes('admin'))
    return <NoAccessPage title={strings.adminOnlyTitle} description={strings.adminOnlyBody} showSignIn={false} />;
  return <Onboarding tenantId={me.data.activeTenant.id} />;
}

export const onboardingRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/admin/onboarding',
  component: OnboardingPage,
});
