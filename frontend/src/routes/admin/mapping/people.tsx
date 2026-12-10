import { createRoute } from '@tanstack/react-router';
import { rootRoute } from '../../__root';
import { NoAccessPage } from '@/components/NoAccessPage';
import { useMe } from '@/api/me';
import { PeopleMapping } from '@/features/mapping/PeopleMapping';
import { strings } from '@/strings';

// The API answers 403 to a non-Admin, so the page does not even try to load for one.
function PeopleMappingPage() {
  const me = useMe();
  const isAdmin = me.data && 'roles' in me.data && me.data.roles.includes('admin');
  if (!isAdmin)
    return <NoAccessPage title={strings.adminOnlyTitle} description={strings.adminOnlyBody} showSignIn={false} />;
  return <PeopleMapping />;
}

export const mappingPeopleRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/admin/mapping/people',
  component: PeopleMappingPage,
});
