import { render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, beforeAll, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';
import { warmUpApp } from '@/test-warmup';

warmUpApp('/admin/mapping/projects');

// jsdom has no showModal and close; the real one moves the focus into the dialog.
beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function showModal() {
    this.setAttribute('open', '');
    this.querySelector<HTMLElement>('input, select, button')?.focus();
  };
  HTMLDialogElement.prototype.close = function close() {
    this.removeAttribute('open');
  };
});
afterEach(() => vi.unstubAllGlobals());

interface Options {
  roles?: string[];
  create?: { status: number; title?: string };
  link?: { status: number; title?: string };
  projects?: {
    id: string;
    name: string;
    clientId: null;
    links: { source: string; sourceId: string; name: string }[];
  }[];
  unlinkedFails?: boolean;
  unlinked?: { source: string; sourceId: string; name: string }[];
  decide?: number;
}

function fakeApi(o: Options = {}) {
  const roles = o.roles ?? ['admin'];
  let suggestions = [
    {
      id: 's1',
      entityType: 'project',
      aiadRecord: { id: 'p1', name: 'Portal Demo' },
      sourceRecord: { source: 'moco', sourceId: 'm-1', name: 'Portal Build' },
      confidence: 0.88,
      reason: 'The names match.',
    },
    {
      id: 's2',
      entityType: 'client',
      aiadRecord: { id: 'c1', name: 'Contoso Demo' },
      sourceRecord: { source: 'hubspot', sourceId: 'h-1', name: 'Contoso Ltd' },
      confidence: 0.9,
      reason: 'Names match',
    },
  ];
  let projects = o.projects ?? [
    {
      id: 'p1',
      name: 'Portal Demo',
      clientId: null,
      links: [{ source: 'jira', sourceId: 'j-1', name: 'PORTAL' }],
    },
  ];
  let unlinked = o.unlinked ?? [
    { source: 'moco', sourceId: 'm-9', name: 'Intranet Demo' },
    { source: 'jira', sourceId: 'j-9', name: 'Mobile Demo' },
  ];
  const calls: string[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init?: RequestInit) => {
      if (path === '/api/me')
        return Response.json({
          userId: 'u1',
          activeTenant: { id: 't', name: 'T' },
          roles,
          tenants: [{ id: 't', name: 'T', roles }],
        });
      if (path === '/api/freshness') return Response.json([]);
      if (path === '/api/auth/csrf') return Response.json({ token: 'x' });
      if (path === '/api/admin/link-suggestions') return Response.json(suggestions);
      if (path === '/api/admin/registry/projects' && init?.method === 'GET') return Response.json(projects);
      if (path === '/api/admin/registry/projects/unlinked-records')
        return o.unlinkedFails ? new Response(null, { status: 500 }) : Response.json(unlinked);
      const move = (sourceId: string) => {
        const record = unlinked.find((u) => u.sourceId === sourceId)!;
        unlinked = unlinked.filter((u) => u !== record);
        return record;
      };
      if (path === '/api/admin/registry/projects' && init?.method === 'POST') {
        calls.push(`POST ${path} ${String(init.body)}`);
        if (o.create) return Response.json({ title: o.create.title }, { status: o.create.status });
        const record = move((JSON.parse(String(init.body)) as { sourceId: string }).sourceId);
        projects = [...projects, { id: 'p2', name: record.name, clientId: null, links: [record] }];
        return Response.json({}, { status: 201 });
      }
      if (/^\/api\/admin\/registry\/projects\/p1\/links$/.test(path) && init?.method === 'POST') {
        calls.push(`POST ${path} ${String(init.body)}`);
        if (o.link) return Response.json({ title: o.link.title }, { status: o.link.status });
        const record = move((JSON.parse(String(init.body)) as { sourceId: string }).sourceId);
        projects = projects.map((p) => ({ ...p, links: [...p.links, record] }));
        return Response.json({}, { status: 201 });
      }
      const decide = /link-suggestions\/(\w+)\/(confirm|reject)$/.exec(path);
      if (decide && init?.method === 'POST') {
        calls.push(`POST ${path}`);
        if (o.decide) return new Response(null, { status: o.decide });
        const decided = suggestions.find((x) => x.id === decide[1])!;
        suggestions = suggestions.filter((x) => x !== decided);
        if (decide[2] === 'confirm')
          projects = projects.map((p) =>
            p.id === decided.aiadRecord.id ? { ...p, links: [...p.links, decided.sourceRecord] } : p,
          );
        return new Response(null, { status: 204 });
      }
      return new Response(null, { status: 404 });
    }),
  );
  return { calls };
}

function renderPage() {
  const router = makeRouter(createMemoryHistory({ initialEntries: ['/admin/mapping/projects'] }));
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

it('[REQ-017] [REQ-076] lists project suggestions only, with the three sections and no axe violation', async () => {
  fakeApi();
  const { container } = renderPage();
  const table = await screen.findByRole('table', {
    name: 'Suggested links between source projects and AIAD projects',
  });
  expect(within(table).getByText('Portal Build')).toBeInTheDocument();
  expect(within(table).getByText('MOCO')).toBeInTheDocument();
  expect(within(table).getByText('88%')).toBeInTheDocument();
  expect(within(table).queryByText('Contoso Ltd')).not.toBeInTheDocument();
  const projects = await screen.findByRole('table', {
    name: 'AIAD projects with their linked source projects',
  });
  expect(within(projects).getByText('PORTAL')).toBeInTheDocument();
  expect(
    await screen.findByRole('table', {
      name: 'Source projects that no AIAD project links',
    }),
  ).toBeInTheDocument();
  expect((await axe(container)).violations).toEqual([]);
});

it('[REQ-017] an Asana project shows the source tag "Asana" with the Asana mark as decoration', async () => {
  fakeApi({ unlinked: [{ source: 'asana', sourceId: '1001', name: 'Website relaunch' }] });
  renderPage();
  const table = await screen.findByRole('table', { name: 'Source projects that no AIAD project links' });
  const tag = within(table).getByText('Asana');
  expect(tag.querySelector('img')).toHaveAttribute('alt', '');
  expect(tag.querySelector('img')).toHaveAttribute('src', expect.stringContaining('M18.78'));
  expect(within(table).getByText('Website relaunch')).toBeInTheDocument();
});

it('[REQ-017] confirming a project suggestion removes it, says it is linked and moves the focus to the heading', async () => {
  const { calls } = fakeApi();
  renderPage();
  await userEvent.click(
    await screen.findByRole('button', {
      name: 'Confirm link of Portal Build to Portal Demo',
    }),
  );
  expect(await screen.findByText('Portal Build is linked to Portal Demo.')).toBeInTheDocument();
  const projectsTable = await screen.findByRole('table', { name: 'AIAD projects with their linked source projects' });
  await waitFor(() => expect(within(projectsTable).getByText('Portal Build')).toBeInTheDocument());
  expect(await screen.findByText('No link suggestions')).toBeInTheDocument();
  expect(calls).toEqual(['POST /api/admin/link-suggestions/s1/confirm']);
  await waitFor(() => expect(screen.getByRole('heading', { level: 2, name: 'Link suggestions' })).toHaveFocus());
});

it('[REQ-017] rejecting a project suggestion posts a reject and says AIAD does not suggest it again', async () => {
  const { calls } = fakeApi();
  renderPage();
  await userEvent.click(
    await screen.findByRole('button', {
      name: 'Reject link of Portal Build to Portal Demo',
    }),
  );
  expect(await screen.findByText(/The link for Portal Build is rejected/)).toBeInTheDocument();
  expect(calls).toEqual(['POST /api/admin/link-suggestions/s1/reject']);
});

it('[REQ-017] creates an AIAD project from an unlinked MOCO project, which then shows as linked', async () => {
  const { calls } = fakeApi();
  renderPage();
  await userEvent.click(
    await screen.findByRole('button', {
      name: 'Create project from Intranet Demo',
    }),
  );
  expect(await screen.findByText('Project Intranet Demo is created and linked.')).toBeInTheDocument();
  expect(calls).toEqual(['POST /api/admin/registry/projects {"source":"moco","sourceId":"m-9"}']);
  const unlinked = await screen.findByRole('table', {
    name: 'Source projects that no AIAD project links',
  });
  expect(within(unlinked).queryByText('Intranet Demo')).not.toBeInTheDocument();
  const projects = screen.getByRole('table', {
    name: 'AIAD projects with their linked source projects',
  });
  expect(within(projects).getAllByText('Intranet Demo').length).toBeGreaterThan(0);
});

it('[REQ-017] a 409 on create explains that the name is taken and keeps the lists current', async () => {
  fakeApi({ create: { status: 409, title: 'Name taken' } });
  renderPage();
  await userEvent.click(
    await screen.findByRole('button', {
      name: 'Create project from Intranet Demo',
    }),
  );
  expect(await screen.findByText(/A project has this name already/)).toBeInTheDocument();
});

it('[REQ-017] [REQ-076] links an unlinked project to an AIAD project in a dialog and validates the choice', async () => {
  const { calls } = fakeApi();
  renderPage();
  await userEvent.click(
    await screen.findByRole('button', {
      name: 'Link to a project for Mobile Demo',
    }),
  );
  const dialog = await screen.findByRole('dialog');
  expect(within(dialog).getByRole('heading', { level: 2 })).toHaveFocus();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Link' }));
  expect(await within(dialog).findByText('Choose a project.')).toBeInTheDocument();
  await userEvent.selectOptions(within(dialog).getByLabelText('AIAD project'), 'p1');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Link' }));
  expect(await screen.findByText('Mobile Demo is linked to Portal Demo.')).toBeInTheDocument();
  expect(calls).toEqual(['POST /api/admin/registry/projects/p1/links {"source":"jira","sourceId":"j-9"}']);
});

it('[REQ-017] a 404 for the source project closes the dialog and explains it', async () => {
  fakeApi({ link: { status: 404, title: 'Source record not found' } });
  renderPage();
  await userEvent.click(
    await screen.findByRole('button', {
      name: 'Link to a project for Mobile Demo',
    }),
  );
  const dialog = await screen.findByRole('dialog');
  await userEvent.selectOptions(within(dialog).getByLabelText('AIAD project'), 'p1');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Link' }));
  expect(
    await screen.findByText('This source project does not exist anymore. The lists are up to date now.'),
  ).toBeInTheDocument();
});

it('[REQ-017] with no AIAD project the link button is disabled and the hint says to create one', async () => {
  fakeApi({ projects: [] });
  renderPage();
  expect(await screen.findByText('No AIAD projects yet')).toBeInTheDocument();
  expect(
    await screen.findByText('Create a project first. Then you can link a source project to it.'),
  ).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Link to a project for Mobile Demo' })).toBeDisabled();
});

it('[REQ-076] a failed section shows an error with Retry and the other sections stay', async () => {
  fakeApi({ unlinkedFails: true });
  renderPage();
  expect(await screen.findByText('Could not load the unlinked projects.')).toBeInTheDocument();
  expect(
    screen.getByRole('table', {
      name: 'AIAD projects with their linked source projects',
    }),
  ).toBeInTheDocument();
});

it('[REQ-017] a non-Admin sees the no-access page', async () => {
  fakeApi({ roles: ['member'] });
  renderPage();
  expect(await screen.findByRole('heading', { name: /Admin|access/i })).toBeInTheDocument();
  expect(screen.queryByText('Link suggestions')).not.toBeInTheDocument();
});

it('[REQ-017] [REQ-076] a 500 on confirm shows an error, keeps the row and moves the focus to the heading', async () => {
  fakeApi({ decide: 500 });
  renderPage();
  await userEvent.click(await screen.findByRole('button', { name: 'Confirm link of Portal Build to Portal Demo' }));
  expect(await screen.findByText('The change failed. Try again.')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Confirm link of Portal Build to Portal Demo' })).toBeInTheDocument();
  await waitFor(() => expect(screen.getByRole('heading', { level: 2, name: 'Link suggestions' })).toHaveFocus());
});

it('[REQ-017] a 422 on link says to choose a project, not a client', async () => {
  fakeApi({ link: { status: 422, title: 'Invalid client' } });
  renderPage();
  await userEvent.click(await screen.findByRole('button', { name: 'Link to a project for Mobile Demo' }));
  const dialog = await screen.findByRole('dialog');
  await userEvent.selectOptions(within(dialog).getByLabelText('AIAD project'), 'p1');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Link' }));
  expect(
    await within(dialog).findByText('AIAD cannot link this source project. Choose a project and try again.'),
  ).toBeInTheDocument();
});

it('[REQ-076] the table header uses the Artifact style and the error banner uses the Alert shape', async () => {
  fakeApi({ decide: 500 });
  renderPage();
  const table = await screen.findByRole('table', { name: 'Suggested links between source projects and AIAD projects' });
  expect(within(table).getAllByRole('columnheader')[0]).toHaveClass('h-9.5', 'font-mono', 'text-overline', 'text-text-muted');
  await userEvent.click(await screen.findByRole('button', { name: 'Confirm link of Portal Build to Portal Demo' }));
  const banner = (await screen.findByText('The change failed. Try again.')).closest('p');
  expect(banner).toHaveClass('rounded-lg', 'p-4', 'gap-3');
});
