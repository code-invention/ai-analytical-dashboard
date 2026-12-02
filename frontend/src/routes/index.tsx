import { useQuery } from '@tanstack/react-query';
import { createRoute } from '@tanstack/react-router';
import { rootRoute } from './__root';
import { checkSkeleton } from '@/lib/skeleton';
import { strings } from '@/strings';

function HomePage() {
  const check = useQuery({ queryKey: ['skeleton'], queryFn: checkSkeleton, retry: false });
  const dbStatus = check.isPending ? strings.dbChecking : check.isError ? strings.dbDown : strings.dbOk;
  return (
    <>
      <h1 className="text-2xl font-semibold">{strings.homeTitle}</h1>
      <p className="mt-2 text-text-secondary">{strings.homeIntro}</p>
      <p role="status" className="mt-4 text-text-secondary">
        {dbStatus}
      </p>
    </>
  );
}

export const indexRoute = createRoute({ getParentRoute: () => rootRoute, path: '/', component: HomePage });
