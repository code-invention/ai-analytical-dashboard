import { createRoute } from '@tanstack/react-router';
import { rootRoute } from './__root';
import { strings } from '@/strings';

function HomePage() {
  return (
    <>
      <h1 className="text-2xl font-semibold">{strings.homeTitle}</h1>
      <p className="mt-2 text-slate-700">{strings.homeIntro}</p>
    </>
  );
}

export const indexRoute = createRoute({ getParentRoute: () => rootRoute, path: '/', component: HomePage });
