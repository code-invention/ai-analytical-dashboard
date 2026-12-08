import { createRoute } from '@tanstack/react-router';
import { rootRoute } from '../../__root';
import { PageHeader } from '@/components/shell/PageHeader';
import { ErrorState } from '@/components/ui/error-state';
import { useMe } from '@/api/me';
import { ClientMapping } from '@/features/mapping/ClientMapping';
import { mappingStrings as s } from '@/features/mapping/strings';

// The API answers 403 to a non-Admin, so the page does not even try to load for one.
function ClientMappingPage() {
  const me = useMe();
  const isAdmin = me.data && 'roles' in me.data && me.data.roles.includes('admin');
  if (!isAdmin)
    return (
      <>
        <PageHeader title={s.title} />
        <ErrorState title={s.adminOnly} description={s.adminOnlyBody} />
      </>
    );
  return <ClientMapping />;
}

export const mappingClientsRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/admin/mapping/clients',
  component: ClientMappingPage,
});
