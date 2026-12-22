import userEvent from '@testing-library/user-event';
import { render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { afterEach, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';

const SESSION = '22222222-2222-4222-8222-222222222222';
const BOARD = '11111111-1111-4111-8111-111111111111';

afterEach(() => vi.unstubAllGlobals());

it('[REQ-040] the chat page opens the conversation of the URL and keeps the open conversation in the URL', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string) => {
      if (path === '/api/me')
        return Response.json({
          userId: 'u1',
          activeTenant: { id: 't', name: 'T', roles: ['management'] },
          roles: ['management'],
          tenants: [],
        });
      if (path === '/api/chat/sessions')
        return Response.json([{ id: SESSION, title: 'Team hours', createdAt: '2026-12-18T10:00:00Z' }]);
      if (path === `/api/chat/sessions/${SESSION}`)
        return Response.json({
          messages: [
            { role: 'user', text: 'Build it' },
            { role: 'assistant', text: 'The dashboard is ready.' },
          ],
        });
      return new Response(null, { status: 404 });
    }),
  );
  const router = makeRouter(
    createMemoryHistory({ initialEntries: [`/chat?sessionId=${SESSION}&dashboardId=${BOARD}`] }),
  );
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  const user = userEvent.setup();

  // A link back from a preview, or a reload, shows the conversation again.
  expect(await screen.findByText('The dashboard is ready.')).toBeInTheDocument();

  await user.click(screen.getByRole('button', { name: 'New conversation' }));
  await waitFor(() => expect(router.state.location.search).toEqual({ dashboardId: BOARD }));
  expect(screen.queryByText('The dashboard is ready.')).not.toBeInTheDocument();

  await user.click(screen.getByRole('button', { name: 'Team hours' }));
  await waitFor(() => expect(router.state.location.search).toEqual({ dashboardId: BOARD, sessionId: SESSION }));
  expect(await screen.findByText('The dashboard is ready.')).toBeInTheDocument();
});
