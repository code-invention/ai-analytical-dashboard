import { cleanup, configure, render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { axe } from 'jest-axe';
import { beforeAll, vi } from 'vitest';
import { makeRouter } from '@/router';

// The first render in a test file builds the router, the shell, the route and the jsdom style cache, and runs the
// first axe check. That takes seconds on a busy machine and would fall into the first test, which waits only 1 s.
// One warm-up render of the route gives that cost its own hook budget, so each test waits only for its own data.
// A file whose first test needs data passes its own stub and a ready wait, so the warm-up renders the real list.
export function warmUpApp(path = '/', stub?: () => void, ready?: () => Promise<unknown>) {
  // On a busy machine one wait for a rendered route takes 1 to 2 s (0.1 s alone), so the 1 s default fails. Each wait
  // of the file gets 5 s; a wait that never becomes true still fails, so this hides no race. It is per file, set here,
  // and changes no test timeout and no global setting.
  configure({ asyncUtilTimeout: 5000 });
  beforeAll(async () => {
    const tenant = { id: 't', name: 'T', roles: ['admin'] };
    if (stub) stub();
    else
      vi.stubGlobal(
        'fetch',
        vi.fn(async (url: string) => {
          if (url === '/api/me') return Response.json({ userId: 'u1', activeTenant: tenant, roles: ['admin'], tenants: [tenant] });
          if (url === '/api/freshness' || url === '/api/admin/connectors') return Response.json([]);
          return new Response(null, { status: 404 });
        }),
      );
    const { container } = render(
      <QueryClientProvider client={new QueryClient()}>
        <RouterProvider router={makeRouter(createMemoryHistory({ initialEntries: [path] }))} />
      </QueryClientProvider>,
    );
    await screen.findByRole('main', {}, { timeout: 50_000 });
    if (ready) await ready();
    // A route shows no heading while its data is missing, so this wait is short and may end without one.
    else await screen.findByRole('heading', { level: 1 }, { timeout: 3000 }).catch(() => undefined);
    await axe(container);
    cleanup();
    vi.unstubAllGlobals();
  }, 60_000);
}
