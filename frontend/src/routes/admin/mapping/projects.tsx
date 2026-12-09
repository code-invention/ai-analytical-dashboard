import { createRoute } from '@tanstack/react-router';
import { rootRoute } from '../../__root';
import { NoAccessPage } from '@/components/NoAccessPage';
import { useMe } from '@/api/me';
import { ProjectMapping } from '@/features/mapping/ProjectMapping';
import { strings } from '@/strings';

// The API answers 403 to a non-Admin, so the page does not even try to load for one.
function ProjectMappingPage() {
  const me = useMe();
  const isAdmin = me.data && 'roles' in me.data && me.data.roles.includes('admin');
  if (!isAdmin)
    return <NoAccessPage title={strings.adminOnlyTitle} description={strings.adminOnlyBody} showSignIn={false} />;
  return <ProjectMapping />;
}

export const mappingProjectsRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/admin/mapping/projects',
  component: ProjectMappingPage,
});
