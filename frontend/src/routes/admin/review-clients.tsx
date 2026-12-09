import { createRoute } from '@tanstack/react-router';
import { rootRoute } from '../__root';
import { NoAccessPage } from '@/components/NoAccessPage';
import { PageHeader } from '@/components/shell/PageHeader';
import { ErrorState } from '@/components/ui/error-state';
import { useMe } from '@/api/me';
import { isReviewSource } from '@/features/data-sources/api';
import { ReviewClients } from '@/features/data-sources/ReviewClients';
import { reviewStrings as s } from '@/features/data-sources/strings';
import { strings } from '@/strings';

// The API answers 403 to a non-Admin, so the page does not even try to load for one.
function ReviewClientsPage() {
  const me = useMe();
  const { source } = reviewClientsRoute.useParams();
  if (!me.data || !('roles' in me.data) || !me.data.roles.includes('admin')) return <NoAccessPage title={strings.adminOnlyTitle} description={strings.adminOnlyBody} showSignIn={false} />;
  if (!isReviewSource(source))
    return (
      <>
        <PageHeader title={s.title} />
        <ErrorState title={s.unknownSource} />
      </>
    );
  return <ReviewClients tenantId={me.data.activeTenant.id} source={source} />;
}

export const reviewClientsRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/admin/data-sources/$source/review-clients',
  component: ReviewClientsPage,
});
