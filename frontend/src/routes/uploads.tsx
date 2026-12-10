import { createRoute } from '@tanstack/react-router';
import { rootRoute } from './__root';
import { NoAccessPage } from '@/components/NoAccessPage';
import { useMe } from '@/api/me';
import { UploadScreen } from '@/features/uploads/UploadScreen';
import { uploadStrings } from '@/features/uploads/strings';

// The API answers 403 to a user without the Management role, so the page does not offer the upload to one.
function UploadsPage() {
  const me = useMe();
  if (!me.data || !('roles' in me.data) || !me.data.roles.includes('management')) {
    return <NoAccessPage title={uploadStrings.managementOnlyTitle} description={uploadStrings.managementOnlyBody} showSignIn={false} />;
  }
  return <UploadScreen />;
}

export const uploadsRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/uploads',
  component: UploadsPage,
});
