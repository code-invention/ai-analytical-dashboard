import { render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, expect, it, vi } from 'vitest';
import { act } from '@testing-library/react';
import { meQueryKey } from '@/api/me';
import { checklistKey } from './api';
import { makeRouter } from '@/router';
import type { Checklist, ItemKey } from './api';
import { warmUpApp } from '@/test-warmup';

warmUpApp('/admin/onboarding');

afterEach(() => vi.unstubAllGlobals());

const KINDS: Record<ItemKey, 'config' | 'data'> = {
  contact: 'config',
  sources: 'config',
  entraGroups: 'config',
  excludedPages: 'config',
  connectSources: 'data',
  firstImport: 'data',
  reviewClients: 'data',
  standardDashboards: 'data',
};

// Synthetic values only. The href is a trap: the screen must not follow it.
function checklist(open: ItemKey[], over: Partial<Checklist> = {}): Checklist {
  return {
    status: open.some((k) => KINDS[k] === 'config') ? 'onboarding' : 'live',
    complete: !open.some((k) => KINDS[k] === 'config'),
    contactName: '',
    contactEmail: '',
    plannedSources: [],
    excludedPagesReviewed: false,
    items: (Object.keys(KINDS) as ItemKey[]).map((key) => ({
      key,
      kind: KINDS[key],
      state: open.includes(key) ? 'open' : 'done',
      href: open.includes(key) && KINDS[key] === 'data' ? '/trap/from-the-api' : null,
    })),
    ...over,
  };
}

const connector = { source: 'moco', status: 'not_connected', enabled: false, paused: false, lastSuccessAt: null, lastRun: null, counts: {}, firstImport: { state: 'none', runAfter: null } };

function fakeApi(opts: { roles?: string[]; checklist?: Checklist | Response; put?: (body: unknown) => Response } = {}) {
  const roles = opts.roles ?? ['admin'];
  const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
    if (path === '/api/me')
      return Response.json({ userId: 'u1', activeTenant: { id: 't', name: 'T' }, roles, tenants: [{ id: 't', name: 'T', roles }] });
    if (path === '/api/freshness') return Response.json([]);
    if (path === '/api/auth/csrf') return Response.json({ token: 'x' });
    if (path === '/api/admin/connectors') return Response.json([connector]);
    if (path === '/api/admin/prebuilt-dashboards') return Response.json({ state: 'none' });
    if (path === '/api/admin/onboarding-checklist' && init?.method === 'PUT') return opts.put?.(JSON.parse(String(init.body))) ?? Response.json(checklist([]));
    if (path === '/api/admin/onboarding-checklist') {
      const c = opts.checklist ?? checklist(['contact']);
      return c instanceof Response ? c : Response.json(c);
    }
    return new Response(null, { status: 404 });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function renderPage(path = '/admin/onboarding') {
  const router = makeRouter(createMemoryHistory({ initialEntries: [path] }));
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}

it('[REQ-085] shows each item as text with its state and explains the block', async () => {
  fakeApi({ checklist: checklist(['contact', 'entraGroups', 'firstImport']) });
  renderPage();
  expect(await screen.findByRole('heading', { level: 1, name: 'Onboarding' })).toBeInTheDocument();
  expect(await screen.findByRole('alert')).toHaveTextContent('You cannot connect a source until the four setup items are done.');
  expect(screen.getByText('Finish the setup items before you connect a source.')).toBeInTheDocument();
  const setup = await screen.findByRole('list', { name: 'Setup items' });
  expect(within(setup).getAllByRole('listitem')).toHaveLength(4);
  expect(within(within(setup).getByText('Name a contact').closest('li')!).getByText('Open')).toBeInTheDocument();
  expect(within(within(setup).getByText('Choose the sources').closest('li')!).getByText('Done')).toBeInTheDocument();
  // Each list says in words how many items are done.
  expect(screen.getByText('2 of 4 done')).toBeInTheDocument();
  expect(screen.getByText('3 of 4 done')).toBeInTheDocument();
  expect((await axe(document.body)).violations).toEqual([]);
});

it('[REQ-085] the controls of a setup item are in the row of that item', async () => {
  fakeApi({ checklist: checklist(['contact', 'sources', 'excludedPages']) });
  renderPage();
  const setup = await screen.findByRole('list', { name: 'Setup items' });
  const row = (title: string) => within(within(setup).getByText(title).closest('li')!);
  expect(row('Name a contact').getByLabelText('Contact name')).toBeInTheDocument();
  expect(row('Name a contact').getByLabelText('Contact email')).toBeInTheDocument();
  expect(row('Choose the sources').getByRole('group', { name: 'Planned sources' })).toBeInTheDocument();
  expect(row('Choose the sources').getAllByRole('checkbox')).toHaveLength(6);
  expect(row('Review the excluded pages').getByRole('checkbox', { name: 'I reviewed the excluded pages.' })).toBeInTheDocument();
  // The link names the page it opens; it does not repeat the title of the item.
  expect(row('Review the excluded pages').getByRole('link', { name: 'Open the excluded pages' })).toHaveAttribute('href', '/admin/excluded-pages');
  expect(row('Map the Entra groups').queryByRole('checkbox')).toBeNull();
  expect(row('Map the Entra groups').queryByRole('textbox')).toBeNull();
});

it('[REQ-085] a stored review keeps its checkbox ticked and locked, and shows no link', async () => {
  fakeApi({ checklist: checklist(['contact'], { excludedPagesReviewed: true }) });
  renderPage();
  const box = await screen.findByRole('checkbox', { name: 'I reviewed the excluded pages.' });
  expect(box).toBeChecked();
  expect(box).toBeDisabled();
  expect(screen.queryByRole('link', { name: 'Open the excluded pages' })).toBeNull();
});

it('[REQ-085] an open data step links to its own route and ignores the href of the API', async () => {
  fakeApi({ checklist: checklist(['connectSources', 'firstImport', 'reviewClients', 'standardDashboards']) });
  renderPage();
  const hrefs = async (name: string) => (await screen.findByRole('link', { name })).getAttribute('href');
  expect(await hrefs('Open Data sources: Connect the sources')).toBe('/admin/data-sources');
  expect(await hrefs('Open Data sources: Run the first import')).toBe('/admin/data-sources');
  expect(await hrefs('Open Data sources: Standard dashboard')).toBe('/admin/data-sources');
  // Each card on the Data sources page has its own review link, so a HubSpot-only tenant lands on a useful page.
  expect(await hrefs('Open Data sources: Review clients')).toBe('/admin/data-sources');
  expect(document.querySelector('a[href*="trap"]')).toBeNull();
});

it('[REQ-085] a done data step has no link', async () => {
  fakeApi({ checklist: checklist([]) });
  renderPage();
  expect(await screen.findByText('Setup is complete.')).toBeInTheDocument();
  expect(screen.getByText('Your workspace is live.')).toBeInTheDocument();
  expect(screen.queryByRole('link', { name: /^Open Data sources/ })).toBeNull();
});

it('[REQ-085] a live tenant with open items says so, and the subtitle does not ask to wait with real data', async () => {
  fakeApi({ checklist: checklist(['sources'], { status: 'live' }) });
  renderPage();
  const alert = await screen.findByRole('alert');
  expect(alert).toHaveTextContent('Your workspace is live, and some setup items are open.');
  expect(alert).toHaveTextContent('You cannot connect a new source until they are done. Existing connections stay.');
  expect(screen.getByText('The setup state of your workspace and the progress of your data.')).toBeInTheDocument();
  expect(screen.queryByText(/before you connect/)).toBeNull();
});

it('[REQ-085] with every item done and the status still onboarding, the page offers Finish setup and does not say live', async () => {
  fakeApi({ checklist: checklist([], { status: 'onboarding', complete: true }) });
  renderPage();
  expect(await screen.findByText('All setup items are done.')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Finish setup' })).toBeInTheDocument();
  expect(screen.queryByText('Setup is complete.')).toBeNull();
});

it('[REQ-085] Finish setup sends a save without values and then says the workspace is live', async () => {
  const user = userEvent.setup();
  const fetchMock = fakeApi({ checklist: checklist([], { status: 'onboarding', complete: true }), put: () => Response.json(checklist([])) });
  renderPage();
  await user.click(await screen.findByRole('button', { name: 'Finish setup' }));
  expect(await screen.findByText('Setup is complete. Your workspace is live.')).toBeInTheDocument();
  const put = fetchMock.mock.calls.find(([, init]) => init?.method === 'PUT');
  expect(JSON.parse(String(put?.[1]?.body))).toEqual({});
  await waitFor(() => expect(screen.queryByRole('button', { name: 'Finish setup' })).toBeNull());
});

it('[REQ-085] a Finish setup that fails says so and keeps the button', async () => {
  const user = userEvent.setup();
  fakeApi({ checklist: checklist([], { status: 'onboarding', complete: true }), put: () => new Response(null, { status: 500 }) });
  renderPage();
  await user.click(await screen.findByRole('button', { name: 'Finish setup' }));
  expect(await screen.findByText('Could not finish setup. Try again.')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Finish setup' })).toBeInTheDocument();
});

it('[REQ-085] saves the contact, the sources and the review, then says the tenant is live', async () => {
  const user = userEvent.setup();
  const fetchMock = fakeApi({ checklist: checklist(['contact', 'sources', 'excludedPages']) });
  renderPage();
  await user.type(await screen.findByLabelText('Contact name'), 'Ada Example');
  await user.type(screen.getByLabelText('Contact email'), 'ada@example.test');
  await user.click(screen.getByRole('checkbox', { name: 'MOCO' }));
  await user.click(screen.getByRole('checkbox', { name: 'I reviewed the excluded pages.' }));
  await user.click(screen.getByRole('button', { name: 'Save' }));
  expect(await screen.findByText('Saved. Setup is complete and your workspace is live.')).toBeInTheDocument();
  const put = fetchMock.mock.calls.find(([, init]) => init?.method === 'PUT');
  expect(JSON.parse(String(put?.[1]?.body))).toEqual({
    contactName: 'Ada Example',
    contactEmail: 'ada@example.test',
    plannedSources: ['moco'],
    excludedPagesReviewed: true,
  });
});

it('[REQ-085] an invalid email is not sent and the field says why', async () => {
  const user = userEvent.setup();
  const fetchMock = fakeApi();
  renderPage();
  await user.type(await screen.findByLabelText('Contact email'), 'ada@example');
  await user.click(screen.getByRole('button', { name: 'Save' }));
  const field = screen.getByLabelText('Contact email');
  expect(field).toHaveAttribute('aria-invalid', 'true');
  expect(field).toHaveAccessibleDescription(/valid email address/);
  expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'PUT')).toBe(false);
});

it.each(['a@.example.test', 'a@example..test', `${'a'.repeat(65)}@example.test`])('[REQ-085] the email %s is not sent: the field shows the error', async (value) => {
  const user = userEvent.setup();
  const fetchMock = fakeApi();
  renderPage();
  await user.type(await screen.findByLabelText('Contact email'), value);
  await user.click(screen.getByRole('button', { name: 'Save' }));
  expect(screen.getByLabelText('Contact email')).toHaveAttribute('aria-invalid', 'true');
  expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'PUT')).toBe(false);
});

it('[REQ-085] a 422 and a server error show different text', async () => {
  const user = userEvent.setup();
  let status = 422;
  fakeApi({ put: () => new Response(null, { status }) });
  renderPage();
  await user.click(await screen.findByRole('button', { name: 'Save' }));
  expect(await screen.findByText(/could not accept these values/)).toBeInTheDocument();
  status = 500;
  await user.click(screen.getByRole('button', { name: 'Save' }));
  expect(await screen.findByText('Could not save. Try again.')).toBeInTheDocument();
});

it('[REQ-085] a load error shows a retry', async () => {
  fakeApi({ checklist: new Response(null, { status: 500 }) });
  renderPage();
  expect(await screen.findByText('Could not load the checklist.')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument();
});

it('[REQ-085] a user without the Admin role sees no checklist', async () => {
  fakeApi({ roles: ['management'] });
  renderPage();
  expect(await screen.findByText('Only Admins can open this page.')).toBeInTheDocument();
  expect(screen.queryByLabelText('Contact name')).toBeNull();
});

it('[REQ-088] with an open item the Data sources page names it, links to the checklist and offers no Connect', async () => {
  fakeApi({ checklist: checklist(['contact', 'entraGroups']) });
  renderPage('/admin/data-sources');
  expect(await screen.findByText('Finish these setup items first: Name a contact, Map the Entra groups.')).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Open the onboarding checklist' })).toHaveAttribute('href', '/admin/onboarding');
  await screen.findByRole('heading', { level: 2, name: 'MOCO' });
  expect(screen.queryByRole('button', { name: /^Connect/ })).toBeNull();
});

it('[REQ-085] with every item done and the status still onboarding, Data sources offers no Connect and points to Finish setup', async () => {
  fakeApi({ checklist: checklist([], { status: 'onboarding', complete: true }) });
  renderPage('/admin/data-sources');
  expect(await screen.findByText('All setup items are done. Open the onboarding checklist and select Finish setup.')).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Open the onboarding checklist' })).toHaveAttribute('href', '/admin/onboarding');
  await screen.findByRole('heading', { level: 2, name: 'MOCO' });
  expect(screen.queryByRole('button', { name: /^Connect/ })).toBeNull();
});

it('[REQ-088] a live tenant with an open item gets no Connect, sees the item named, and still manages a connected source', async () => {
  const fetchMock = fakeApi({ checklist: checklist(['contact'], { status: 'live' }) });
  fetchMock.mockImplementation(async (path: string) => {
    if (path === '/api/me') return Response.json({ userId: 'u1', activeTenant: { id: 't', name: 'T' }, roles: ['admin'], tenants: [{ id: 't', name: 'T', roles: ['admin'] }] });
    if (path === '/api/freshness') return Response.json([]);
    if (path === '/api/admin/connectors') return Response.json([{ ...connector, source: 'jira', status: 'connected', enabled: true, firstImport: { state: 'succeeded', runAfter: null } }, { ...connector, source: 'moco' }]);
    if (path === '/api/admin/prebuilt-dashboards') return Response.json({ state: 'none' });
    if (path === '/api/admin/onboarding-checklist') return Response.json(checklist(['contact'], { status: 'live' }));
    return new Response(null, { status: 404 });
  });
  renderPage('/admin/data-sources');
  expect(await screen.findByText('Finish these setup items first: Name a contact.')).toBeInTheDocument();
  expect(await screen.findByRole('button', { name: 'Manage Jira' })).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: /^Connect/ })).toBeNull();
});

it('[REQ-088] with no open configuration item the card offers Connect and the page shows no block', async () => {
  fakeApi({ checklist: checklist(['firstImport']) });
  renderPage('/admin/data-sources');
  expect(await screen.findByRole('button', { name: 'Connect MOCO' })).toBeInTheDocument();
  expect(screen.queryByText(/Finish these setup items first/)).toBeNull();
});

it('[REQ-088] a checklist that cannot load does not hide Connect', async () => {
  fakeApi({ checklist: new Response(null, { status: 500 }) });
  renderPage('/admin/data-sources');
  await waitFor(() => expect(screen.getByRole('button', { name: 'Connect MOCO' })).toBeInTheDocument());
});

it('[REQ-085] after a tenant switch with both checklists cached, every field shows the new tenant and Save sends its values', async () => {
  const user = userEvent.setup();
  const fetchMock = fakeApi();
  const a = checklist([], { contactName: 'Ada Alpha', contactEmail: 'ada@alpha.test', plannedSources: ['moco'], excludedPagesReviewed: true });
  const b = checklist(['excludedPages'], { contactName: 'Bo Beta', contactEmail: 'bo@beta.test', plannedSources: ['jira', 'github'], excludedPagesReviewed: false });
  // Cached data never goes stale here, so the switch shows the cached checklist of tenant B at once.
  const client = new QueryClient({ defaultOptions: { queries: { staleTime: Infinity } } });
  const me = (id: string) => ({ userId: 'u1', activeTenant: { id, name: id }, roles: ['admin'], tenants: [] });
  client.setQueryData(meQueryKey, me('tenant-a'));
  client.setQueryData(checklistKey('tenant-a'), a);
  client.setQueryData(checklistKey('tenant-b'), b);
  render(
    <QueryClientProvider client={client}>
      <RouterProvider router={makeRouter(createMemoryHistory({ initialEntries: ['/admin/onboarding'] }))} />
    </QueryClientProvider>,
  );
  expect(await screen.findByLabelText('Contact name')).toHaveValue('Ada Alpha');
  act(() => client.setQueryData(meQueryKey, me('tenant-b')));
  await waitFor(() => expect(screen.getByLabelText('Contact name')).toHaveValue('Bo Beta'));
  expect(screen.getByLabelText('Contact email')).toHaveValue('bo@beta.test');
  expect(screen.getByRole('checkbox', { name: 'Jira' })).toBeChecked();
  expect(screen.getByRole('checkbox', { name: 'GitHub' })).toBeChecked();
  expect(screen.getByRole('checkbox', { name: 'MOCO' })).not.toBeChecked();
  expect(screen.getByRole('checkbox', { name: 'I reviewed the excluded pages.' })).not.toBeChecked();
  await user.click(screen.getByRole('button', { name: 'Save' }));
  await waitFor(() => expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'PUT')).toBe(true));
  const put = fetchMock.mock.calls.find(([, init]) => init?.method === 'PUT');
  expect(JSON.parse(String(put?.[1]?.body))).toEqual({
    contactName: 'Bo Beta',
    contactEmail: 'bo@beta.test',
    plannedSources: ['jira', 'github'],
    excludedPagesReviewed: false,
  });
});

it('[REQ-085] the Save that finishes setup of a tenant that is not live says it is live; a save on a live tenant does not', async () => {
  const user = userEvent.setup();
  // Every item is done and the status is still onboarding: the save sets the tenant live.
  fakeApi({ checklist: checklist([], { status: 'onboarding', complete: true }), put: () => Response.json(checklist([])) });
  renderPage();
  await user.click(await screen.findByRole('button', { name: 'Save' }));
  expect(await screen.findByText('Saved. Setup is complete and your workspace is live.')).toBeInTheDocument();
});

it('[REQ-085] a save on a live tenant with open items says only Saved', async () => {
  const user = userEvent.setup();
  fakeApi({ checklist: checklist(['contact'], { status: 'live' }), put: () => Response.json(checklist(['contact'], { status: 'live' })) });
  renderPage();
  await user.click(await screen.findByRole('button', { name: 'Save' }));
  expect(await screen.findByText('Saved.')).toBeInTheDocument();
});

it('[REQ-085] a save that is still running during a tenant switch does not write into the cache or the form of the other tenant', async () => {
  const user = userEvent.setup();
  let release: () => void = () => {};
  const gate = new Promise<void>((resolve) => (release = resolve));
  const fetchMock = fakeApi();
  const base = fetchMock.getMockImplementation()!;
  fetchMock.mockImplementation(async (path: string, init?: RequestInit) => {
    if (init?.method === 'PUT') {
      await gate;
      return Response.json(checklist([], { contactName: 'Saved For A', contactEmail: 'ada@alpha.test' }));
    }
    return base(path, init);
  });
  const a = checklist(['sources'], { contactName: 'Ada Alpha', contactEmail: 'ada@alpha.test' });
  const b = checklist(['sources'], { contactName: 'Bo Beta', contactEmail: 'bo@beta.test' });
  const client = new QueryClient({ defaultOptions: { queries: { staleTime: Infinity } } });
  const me = (id: string) => ({ userId: 'u1', activeTenant: { id, name: id }, roles: ['admin'], tenants: [] });
  client.setQueryData(meQueryKey, me('tenant-a'));
  client.setQueryData(checklistKey('tenant-a'), a);
  client.setQueryData(checklistKey('tenant-b'), b);
  render(
    <QueryClientProvider client={client}>
      <RouterProvider router={makeRouter(createMemoryHistory({ initialEntries: ['/admin/onboarding'] }))} />
    </QueryClientProvider>,
  );
  await user.click(await screen.findByRole('button', { name: 'Save' }));
  act(() => client.setQueryData(meQueryKey, me('tenant-b')));
  await waitFor(() => expect(screen.getByLabelText('Contact name')).toHaveValue('Bo Beta'));
  await act(async () => release());
  await waitFor(() => expect((client.getQueryData(checklistKey('tenant-a')) as { contactName: string }).contactName).toBe('Saved For A'));
  expect((client.getQueryData(checklistKey('tenant-b')) as { contactName: string }).contactName).toBe('Bo Beta');
  expect(screen.getByLabelText('Contact name')).toHaveValue('Bo Beta');
});
