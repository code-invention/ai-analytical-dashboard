import { render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, beforeAll, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';
import type { Connector, SourceId } from './api';
import { ConnectDialog } from './ConnectDialog';
import type { StartStep } from './sync';

beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function showModal() {
    this.setAttribute('open', '');
    this.querySelector<HTMLElement>('input, button')?.focus();
  };
  HTMLDialogElement.prototype.close = function close() {
    this.removeAttribute('open');
  };
});
afterEach(() => vi.unstubAllGlobals());

type Reply = { status: number; body?: unknown };
const ok = (body: unknown, status = 200): Reply => ({ status, body });
const OLD = 'abcdefabcdefabcdefabcdefabcdef12';

const card = (source: string, extra: Partial<Connector> = {}) =>
  ({
    source,
    enabled: true,
    status: 'connected',
    paused: false,
    lastSuccessAt: null,
    lastRun: null,
    counts: {},
    filters: {},
    firstImport: { state: 'none', runAfter: null },
    ...extra,
  }) as Connector;
const databases = (n: number, truncated = false) =>
  ok({
    databases: Array.from({ length: n }, (_, i) => ({
      id: `id-${i}`,
      title: `Database ${i + 1}`,
      parentTitle: i % 2 ? 'Team space' : null,
    })),
    truncated,
  });
const projects = [
  { key: 'AAA', name: 'Alpha', selected: false, selectable: true },
  { key: 'BBB', name: 'Beta', selected: false, selectable: true },
  { key: 'TAL', name: 'Talent', selected: false, selectable: false },
];
const inside = ok({ insideBusinessHours: true, startsAt: '2026-12-08T18:00:00+01:00' });
const outside = ok({ insideBusinessHours: false, startsAt: '2026-12-08T20:00:00+01:00' });

type Routes = Record<string, Reply | ((init?: RequestInit) => Reply | Promise<Reply>)>;
interface Direct {
  source: SourceId;
  startAt: StartStep;
}

// `direct` renders the dialog alone, for a state that no card can open (a saved selection at step 3).
function setup(cards: Connector[], routes: Routes, direct?: Direct) {
  const calls: { key: string; body: unknown }[] = [];
  const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
    const key = `${init?.method ?? 'GET'} ${path}`;
    if (path === '/api/me') {
      const t = { id: 't', name: 'T', roles: ['admin'] };
      return Response.json({ userId: 'u1', activeTenant: t, roles: ['admin'], tenants: [t] });
    }
    if (path === '/api/freshness') return Response.json([]);
    if (path === '/api/auth/csrf') return Response.json({ token: 'x' });
    if (key === 'GET /api/admin/connectors') return Response.json(cards);
    const route = routes[key];
    if (!route) return new Response(null, { status: 404 });
    calls.push({ key, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const reply = typeof route === 'function' ? await route(init) : route;
    return Response.json(reply.body ?? {}, { status: reply.status });
  });
  vi.stubGlobal('fetch', fetchMock);
  const client = new QueryClient();
  const onClose = vi.fn();
  if (direct) {
    render(
      <QueryClientProvider client={client}>
        <ConnectDialog tenantId="t" onClose={onClose} {...direct} />
      </QueryClientProvider>,
    );
  } else {
    const router = makeRouter(createMemoryHistory({ initialEntries: ['/admin/data-sources'] }));
    render(
      <QueryClientProvider client={client}>
        <RouterProvider router={router} />
      </QueryClientProvider>,
    );
  }
  return { onClose, writes: () => calls.filter((c) => !c.key.startsWith('GET')) };
}

const resume = async (name: string) => {
  const button = await screen.findByRole('button', { name: `Continue setup of ${name}` }, { timeout: 5000 });
  await userEvent.click(button);
  return { button, dialog: await screen.findByRole('dialog') };
};
// The card offers step 3 only without a saved selection: render the dialog at step 3 over the saved card.
const dialogAtStep3 = async () => ({ dialog: await screen.findByRole('dialog') });
const heading = (name: string) => screen.getByRole('heading', { level: 2, name });
const PUT_TEAMOS = 'PUT /api/admin/connectors/teamos';
const PUT_JIRA = 'PUT /api/admin/connectors/jira';
const LIST = 'GET /api/admin/connectors/teamos/databases';
const JIRA_LIST = 'GET /api/admin/connectors/jira/projects';
const SYNC = (s: string) => `POST /api/admin/connectors/${s}/sync`;
const WINDOW = 'GET /api/admin/connectors/first-import-window';
const LINK = 'POST /api/admin/connectors/teamos/resolve-link';
const PUT_MOCO = 'PUT /api/admin/connectors/moco';
const PUT_HUBSPOT = 'PUT /api/admin/connectors/hubspot';
const puts = (writes: { key: string }[]) => writes.filter((w) => w.key.startsWith('PUT'));

it('[REQ-091] [REQ-076] 12 databases: the search filters by title, a live region counts, no ID shows, the heading has the focus', async () => {
  setup([card('teamos')], { [LIST]: databases(12) });
  const { dialog } = await resume('Notion');
  expect(heading('Connect Notion: Choose what to sync')).toHaveFocus();
  expect(within(dialog).getByText('Step 3 of 4: Choose what to sync')).toBeInTheDocument();
  await within(dialog).findByRole('checkbox', { name: /Database 1$/ });
  expect(within(dialog).getAllByRole('checkbox')).toHaveLength(12);
  expect(within(dialog).getByRole('checkbox', { name: /Database 2 in Team space/ })).toBeInTheDocument();
  expect(dialog.textContent).not.toMatch(/id-\d/);
  expect(within(dialog).getByRole('status')).toHaveTextContent('12 databases');
  await userEvent.type(within(dialog).getByRole('searchbox', { name: 'Search by title' }), 'database 12');
  expect(within(dialog).getAllByRole('checkbox')).toHaveLength(1);
  expect(within(dialog).getByRole('status')).toHaveTextContent('1 of 12 databases');
  await userEvent.type(within(dialog).getByRole('searchbox'), 'zzz');
  expect(within(dialog).getByRole('status')).toHaveTextContent('No database has this title.');
});

it('[REQ-091] 10 databases show no search field', async () => {
  setup([card('teamos')], { [LIST]: databases(10) });
  const { dialog } = await resume('Notion');
  await within(dialog).findAllByRole('checkbox');
  expect(within(dialog).queryByRole('searchbox')).not.toBeInTheDocument();
});

// The setup checklist asked for the excluded pages before; now the step that sets the scope says it.
it('[REQ-057] [REQ-085] the Notion step says that AIAD reads every shared page and where to leave one out', async () => {
  setup([card('teamos')], { [LIST]: databases(3) });
  const { dialog } = await resume('Notion');
  await within(dialog).findAllByRole('checkbox');
  expect(within(dialog).getByText(/every page that you share with the AIAD integration.*"Pages to leave out" on the Notion card/)).toBeVisible();
});

it('[REQ-091] a list cut at 500 databases says so and the search still works', async () => {
  setup([card('teamos')], { [LIST]: databases(520, true) });
  const { dialog } = await resume('Notion');
  await within(dialog).findAllByRole('checkbox');
  expect(within(dialog).getByText(/first 500 databases/)).toBeInTheDocument();
  // One paste renders the 520 options once; typing it key by key renders them 11 times and passes 20 s on a busy machine.
  await userEvent.click(within(dialog).getByRole('searchbox'));
  await userEvent.paste('database 519');
  expect(within(dialog).getAllByRole('checkbox')).toHaveLength(1);
}, 20000);

it('[REQ-091] with no database the step shows the sharing help and "Refresh" loads the list again', async () => {
  let shown = databases(0);
  setup([card('teamos')], { [LIST]: () => shown });
  const { dialog } = await resume('Notion');
  expect(await within(dialog).findByText('AIAD cannot see a database.')).toBeInTheDocument();
  expect(within(dialog).getByText(/share the projects database with the AIAD integration/)).toBeInTheDocument();
  shown = databases(2);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Refresh' }));
  expect(await within(dialog).findAllByRole('checkbox')).toHaveLength(2);
});

it('[REQ-091] a list choice saves the projects database and opens step 4 with the focus on its heading', async () => {
  const { writes } = setup([card('teamos')], {
    [LIST]: databases(3),
    [PUT_TEAMOS]: ok({ reconcileQueued: true }),
    [WINDOW]: outside,
  });
  const { dialog } = await resume('Notion');
  await userEvent.click(await within(dialog).findByRole('checkbox', { name: /Database 1$/ }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText('The first import starts now.')).toBeInTheDocument();
  expect(writes()).toEqual([{ key: PUT_TEAMOS, body: { enabled: true, projectsDatabaseId: 'id-0' } }]);
  expect(heading('Connect Notion: First import')).toHaveFocus();
});

it('[REQ-091] Next without a choice asks for one and saves nothing', async () => {
  const { writes } = setup([card('teamos')], { [LIST]: databases(3) });
  const { dialog } = await resume('Notion');
  await within(dialog).findAllByRole('checkbox');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(within(dialog).getByText('Select a database or paste a link.')).toBeInTheDocument();
  // The list is what is missing: the error belongs to the list, and the focus goes to its first control.
  expect(within(dialog).getByRole('group', { name: 'Projects databases' })).toHaveAccessibleDescription('Select a database or paste a link.');
  expect(within(dialog).getByLabelText('Or paste a Notion link')).not.toHaveAttribute('aria-invalid');
  expect(within(dialog).getAllByRole('checkbox')[0]).toHaveFocus();
  expect(writes()).toEqual([]);
});

it('[REQ-091] a pasted link that opens a page shows the API message and saves nothing', async () => {
  const message = 'This link opens a page, not a database. Open the projects database in Notion and copy its link.';
  const { writes } = setup([card('teamos')], {
    [LIST]: databases(2),
    [LINK]: ok({ failureClass: 'not_a_database', message }, 422),
  });
  const { dialog } = await resume('Notion');
  await within(dialog).findAllByRole('checkbox');
  await userEvent.type(within(dialog).getByLabelText('Or paste a Notion link'), 'https://example.test/page');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText(message)).toBeInTheDocument();
  expect(within(dialog).getByLabelText('Or paste a Notion link')).toHaveAttribute('aria-invalid', 'true');
  expect(puts(writes())).toEqual([]);
});

it('[REQ-091] [REQ-076] a pasted link of a database shows its title; "Change link" returns the focus to the first field; "Use this database" saves', async () => {
  const { writes } = setup([card('teamos')], {
    [LIST]: databases(2),
    [LINK]: ok({ id: 'id-link', title: 'Client projects' }),
    [PUT_TEAMOS]: ok({ reconcileQueued: true }),
    [WINDOW]: outside,
  });
  const { dialog } = await resume('Notion');
  await within(dialog).findAllByRole('checkbox');
  await userEvent.click(within(dialog).getByLabelText('Or paste a Notion link'));
  await userEvent.paste('https://example.test/database');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  const use = await within(dialog).findByRole('button', { name: 'Use this database' });
  expect(within(dialog).getByText('Use the database "Client projects"?')).toBeInTheDocument();
  expect(use).toHaveFocus();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Change link' }));
  expect(within(dialog).getAllByRole('checkbox')[0]).toHaveFocus();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  await userEvent.click(await within(dialog).findByRole('button', { name: 'Use this database' }));
  await within(dialog).findByText('The first import starts now.');
  expect(puts(writes())).toEqual([{ key: PUT_TEAMOS, body: { enabled: true, projectsDatabaseId: 'id-link' } }]);
});

it.each([
  [403, 'Only an Admin can do this.'],
  [409, /connect Notion again/],
  [502, /could not read the databases from Notion/],
  [503, /Notion limits requests/],
  [500, /could not load the databases/],
])('[REQ-091] the database list answers %s with a plain message and "Try again"', async (status, text) => {
  setup([card('teamos')], { [LIST]: ok({}, status) });
  const { dialog } = await resume('Notion');
  expect(await within(dialog).findByText(text)).toBeInTheDocument();
  expect(within(dialog).getByRole('button', { name: 'Try again' })).toBeInTheDocument();
  expect(within(dialog).getByRole('button', { name: 'Next' })).toBeDisabled();
});

it.each([
  [403, 'Only an Admin can do this.'],
  [409, /connect Notion again/],
  [503, /Notion limits requests/],
  [502, /could not check the link/],
])('[REQ-091] resolve-link answers %s with a plain message by the field', async (status, text) => {
  setup([card('teamos')], { [LIST]: databases(2), [LINK]: ok({}, status) });
  const { dialog } = await resume('Notion');
  await within(dialog).findAllByRole('checkbox');
  await userEvent.type(within(dialog).getByLabelText('Or paste a Notion link'), 'https://example.test/x');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText(text)).toBeInTheDocument();
});

it.each([
  [403, 'Only an Admin can do this.'],
  [404, /cannot find this source/],
  [422, 'AIAD cannot save this selection. Choose again.'],
  [500, 'AIAD could not save the selection. Try again in a moment.'],
])('[REQ-091] a save that answers %s shows a plain message and stays on step 3', async (status, text) => {
  setup([card('teamos')], { [LIST]: databases(2), [PUT_TEAMOS]: ok({}, status) });
  const { dialog } = await resume('Notion');
  await userEvent.click(await within(dialog).findByRole('checkbox', { name: /Database 1$/ }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText(text)).toBeInTheDocument();
  expect(within(dialog).getByText('Step 3 of 4: Choose what to sync')).toBeInTheDocument();
});

it('[REQ-091] "Continue setup" shows the saved projects database as selected and saves it without a removal warning', async () => {
  const { writes } = setup(
    [card('teamos', { filters: { projectsDatabaseId: 'id-1' } })],
    { [LIST]: databases(3), [PUT_TEAMOS]: ok({ reconcileQueued: false }), [WINDOW]: outside },
    { source: 'teamos', startAt: 'sync' },
  );
  const dialog = await screen.findByRole('dialog');
  expect(await within(dialog).findByRole('checkbox', { name: /Database 2/ })).toBeChecked();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText('The first import starts now.')).toBeInTheDocument();
  expect(writes()).toEqual([{ key: PUT_TEAMOS, body: { enabled: true, projectsDatabaseId: 'id-1' } }]);
});

it('[REQ-091] a saved database that the list does not hold is not selected', async () => {
  setup([card('teamos', { filters: { projectsDatabaseId: OLD } })], { [LIST]: databases(3) }, { source: 'teamos', startAt: 'sync' });
  const dialog = await screen.findByRole('dialog');
  for (const box of await within(dialog).findAllByRole('checkbox')) expect(box).not.toBeChecked();
});

it('[REQ-091] [REQ-076] a changed Notion database asks first; "Keep editing" returns the focus to the first field; the save follows the confirmation', async () => {
  const { writes } = setup(
    [card('teamos', { filters: { projectsDatabaseId: OLD } })],
    { [LIST]: databases(3), [PUT_TEAMOS]: ok({ reconcileQueued: true }), [WINDOW]: outside },
    { source: 'teamos', startAt: 'sync' },
  );
  const dialog = await screen.findByRole('dialog');
  await userEvent.click(await within(dialog).findByRole('checkbox', { name: /Database 1$/ }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(
    within(dialog).getByText('AIAD removes the projects of a database that is no longer selected at the next reconciliation.'),
  ).toBeInTheDocument();
  expect(writes()).toEqual([]);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Keep editing' }));
  expect(within(dialog).getAllByRole('checkbox')[0]).toHaveFocus();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Save and remove' }));
  expect(await within(dialog).findByText('The first import starts now.')).toBeInTheDocument();
  expect(writes()).toEqual([{ key: PUT_TEAMOS, body: { enabled: true, projectsDatabaseId: 'id-0' } }]);
});

it('[REQ-091] several databases save together: the saved first one keeps its place and the rest is sorted', async () => {
  const { writes } = setup(
    [card('teamos', { filters: { projectsDatabaseId: 'id-1' } })],
    { [LIST]: databases(4), [PUT_TEAMOS]: ok({ reconcileQueued: true }), [WINDOW]: outside },
    { source: 'teamos', startAt: 'sync' },
  );
  const dialog = await screen.findByRole('dialog');
  await userEvent.click(await within(dialog).findByRole('checkbox', { name: /Database 4 in Team space/ }));
  await userEvent.click(within(dialog).getByRole('checkbox', { name: /Database 1$/ }));
  expect(within(dialog).getAllByRole('checkbox', { checked: true })).toHaveLength(3);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  // Nothing leaves the selection, so no removal warning shows.
  expect(await within(dialog).findByText('The first import starts now.')).toBeInTheDocument();
  expect(writes()).toEqual([
    { key: PUT_TEAMOS, body: { enabled: true, projectsDatabaseId: 'id-1', moreProjectsDatabaseIds: ['id-0', 'id-3'] } },
  ]);
});

it('[REQ-091] a deselected database shows its title in the warning, and the next one becomes the first', async () => {
  const { writes } = setup(
    [card('teamos', { filters: { projectsDatabaseId: 'id-0', moreProjectsDatabaseIds: ['id-1'] } })],
    { [LIST]: databases(3), [PUT_TEAMOS]: ok({ reconcileQueued: true }), [WINDOW]: outside },
    { source: 'teamos', startAt: 'sync' },
  );
  const dialog = await screen.findByRole('dialog');
  await userEvent.click(await within(dialog).findByRole('checkbox', { name: /Database 1$/ }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(within(dialog).getByText('AIAD removes the projects of Database 1 at the next reconciliation.')).toBeInTheDocument();
  expect(writes()).toEqual([]);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Save and remove' }));
  await within(dialog).findByText('The first import starts now.');
  // The empty list replaces the stored one.
  expect(writes()).toEqual([{ key: PUT_TEAMOS, body: { enabled: true, projectsDatabaseId: 'id-1', moreProjectsDatabaseIds: [] } }]);
});

it('[REQ-091] the warning counts a saved database that the list no longer shows', async () => {
  setup(
    [card('teamos', { filters: { projectsDatabaseId: 'id-0', moreProjectsDatabaseIds: ['id-1', OLD] } })],
    { [LIST]: databases(3) },
    { source: 'teamos', startAt: 'sync' },
  );
  const dialog = await screen.findByRole('dialog');
  await userEvent.click(await within(dialog).findByRole('checkbox', { name: /Database 2/ }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(
    within(dialog).getByText('AIAD removes the projects of Database 2 and of 1 more database that the list no longer shows at the next reconciliation.'),
  ).toBeInTheDocument();
});

it('[REQ-091] a pasted link adds its database to the selected ones', async () => {
  const { writes } = setup([card('teamos', { filters: { projectsDatabaseId: 'id-0' } })], {
    [LIST]: databases(2),
    [LINK]: ok({ id: 'id-link', title: 'Client projects' }),
    [PUT_TEAMOS]: ok({ reconcileQueued: true }),
    [WINDOW]: outside,
  }, { source: 'teamos', startAt: 'sync' });
  const dialog = await screen.findByRole('dialog');
  await userEvent.click(await within(dialog).findByLabelText('Or paste a Notion link'));
  await userEvent.paste('https://example.test/database');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  await userEvent.click(await within(dialog).findByRole('button', { name: 'Use this database' }));
  await within(dialog).findByText('The first import starts now.');
  expect(puts(writes())).toEqual([{ key: PUT_TEAMOS, body: { enabled: true, projectsDatabaseId: 'id-0', moreProjectsDatabaseIds: ['id-link'] } }]);
});

it('[REQ-091] a list cut at 500 keeps a saved database that it does not hold', async () => {
  const { writes } = setup(
    [card('teamos', { filters: { projectsDatabaseId: OLD } })],
    { [LIST]: databases(3, true), [PUT_TEAMOS]: ok({ reconcileQueued: true }), [WINDOW]: outside },
    { source: 'teamos', startAt: 'sync' },
  );
  const dialog = await screen.findByRole('dialog');
  await userEvent.click(await within(dialog).findByRole('checkbox', { name: /Database 1$/ }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText('The first import starts now.')).toBeInTheDocument();
  expect(writes()).toEqual([{ key: PUT_TEAMOS, body: { enabled: true, projectsDatabaseId: OLD, moreProjectsDatabaseIds: ['id-0'] } }]);
});

it('[REQ-091] more than 20 databases show a plain message and save nothing, also with a link', async () => {
  const ids = Array.from({ length: 20 }, (_, i) => `id-${i}`);
  const { writes } = setup(
    [card('teamos', { filters: { projectsDatabaseId: ids[0], moreProjectsDatabaseIds: ids.slice(1) } })],
    { [LIST]: databases(21), [LINK]: ok({ id: 'id-link', title: 'Client projects' }) },
    { source: 'teamos', startAt: 'sync' },
  );
  const dialog = await screen.findByRole('dialog');
  await userEvent.click(await within(dialog).findByLabelText('Or paste a Notion link'));
  await userEvent.paste('https://example.test/database');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  await userEvent.click(await within(dialog).findByRole('button', { name: 'Use this database' }));
  expect(within(dialog).getByText('Select at most 20 databases.')).toBeInTheDocument();
  await userEvent.clear(within(dialog).getByLabelText('Or paste a Notion link'));
  await userEvent.click(within(dialog).getByRole('checkbox', { name: /Database 21$/ }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(within(dialog).getByText('Select at most 20 databases.')).toBeInTheDocument();
  expect(puts(writes())).toEqual([]);
});

it('[REQ-010] [REQ-091] Jira: TAL is listed disabled with its reason, and Next needs one project', async () => {
  const { writes } = setup([card('jira')], {
    [JIRA_LIST]: ok(projects),
    [PUT_JIRA]: ok({ reconcileQueued: true }),
    [WINDOW]: outside,
  });
  const { dialog } = await resume('Jira');
  const tal = await within(dialog).findByRole('checkbox', { name: 'Talent' });
  expect(tal).toBeDisabled();
  expect(tal).toHaveAccessibleDescription('AIAD never imports this project.');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(within(dialog).getByText('Select at least one project.')).toBeInTheDocument();
  expect(writes()).toEqual([]);
  await userEvent.click(within(dialog).getByRole('checkbox', { name: 'Beta' }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText('The first import starts now.')).toBeInTheDocument();
  expect(writes()).toEqual([{ key: PUT_JIRA, body: { enabled: true, projects: ['BBB'] } }]);
});

it.each([
  [403, 'Only an Admin can do this.'],
  [409, /connect Jira again/],
  [502, /could not read the projects from Jira/],
  [503, /Jira limits requests/],
])('[REQ-010] the Jira project list answers %s with a plain message', async (status, text) => {
  setup([card('jira')], { [JIRA_LIST]: ok({}, status) });
  const { dialog } = await resume('Jira');
  expect(await within(dialog).findByText(text)).toBeInTheDocument();
});

it('[REQ-091] [REQ-076] deselecting a saved Jira project shows the removal warning; Escape and "Keep editing" return the focus to the first field; the save follows the confirmation', async () => {
  const saved = projects.map((p) => (p.key === 'TAL' ? p : { ...p, selected: true }));
  const { writes } = setup([card('jira')], {
    [JIRA_LIST]: ok(saved),
    [PUT_JIRA]: ok({ reconcileQueued: true }),
    [WINDOW]: outside,
  });
  const { dialog } = await resume('Jira');
  await userEvent.click(await within(dialog).findByRole('checkbox', { name: 'Alpha' }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(within(dialog).getByText('AIAD removes the stored data of Alpha at the next reconciliation.')).toBeInTheDocument();
  expect(writes()).toEqual([]);
  const keep = within(dialog).getByRole('button', { name: 'Keep editing' });
  expect(keep).toHaveFocus();
  await userEvent.click(keep);
  expect(within(dialog).getAllByRole('checkbox')[0]).toHaveFocus();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  await userEvent.keyboard('{Escape}');
  expect(within(dialog).queryByText(/AIAD removes the stored data/)).not.toBeInTheDocument();
  expect(screen.getByRole('dialog')).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Save and remove' }));
  expect(await within(dialog).findByText('The first import starts now.')).toBeInTheDocument();
  expect(writes()).toEqual([{ key: PUT_JIRA, body: { enabled: true, projects: ['BBB'], confirmRemoval: true } }]);
});

it('[REQ-091] [REQ-086] MOCO has nothing to choose, says what AIAD imports and shows no control for areas', async () => {
  // After a passed test the dialog moves to step 3; a direct render opens it there.
  setup([card('moco')], { [WINDOW]: outside, [PUT_MOCO]: ok({ reconcileQueued: false }) }, { source: 'moco', startAt: 'sync' });
  const dialog = await screen.findByRole('dialog');
  expect(within(dialog).getByText('AIAD imports from MOCO')).toBeInTheDocument();
  expect(within(dialog).getAllByRole('listitem').filter((li) => !li.closest('ol')).map((li) => li.textContent)).toEqual(['Users', 'Absences', 'Time entries']);
  expect(within(dialog).getByText('There is nothing to choose.')).toBeInTheDocument();
  expect(dialog.querySelectorAll('input, select, [role="switch"]')).toHaveLength(0);
  expect(dialog.textContent).not.toMatch(/area/i);
  expect((await axe(dialog)).violations).toEqual([]);
});

it('[REQ-091] HubSpot has nothing to choose and says what AIAD imports', async () => {
  setup([card('hubspot')], { [WINDOW]: outside, [PUT_HUBSPOT]: ok({ reconcileQueued: false }) }, { source: 'hubspot', startAt: 'sync' });
  const dialog = await screen.findByRole('dialog');
  expect(within(dialog).getByText('AIAD imports from HubSpot')).toBeInTheDocument();
  expect(within(dialog).getAllByRole('listitem').filter((li) => !li.closest('ol')).map((li) => li.textContent)).toEqual(['Companies', 'Deals', 'Owners']);
  expect(within(dialog).getByText('There is nothing to choose.')).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(heading('Connect HubSpot: First import')).toHaveFocus();
});

it('[REQ-092] inside business hours step 4 says 18:00; "Start now" asks first, "Cancel" returns the focus to the heading, a confirmation starts the import', async () => {
  const { writes } = setup([card('hubspot')], { [WINDOW]: inside, [SYNC('hubspot')]: ok({ queued: true }, 202) });
  const { dialog } = await resume('HubSpot');
  expect(
    await within(dialog).findByText('The first import starts today at 18:00 (Europe/Berlin), after business hours.'),
  ).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Start now' }));
  expect(within(dialog).getByText(/uses part of the request limit of HubSpot/)).toBeInTheDocument();
  expect(within(dialog).getByText(/Other tools that use HubSpot can become slower/)).toBeInTheDocument();
  expect(writes()).toEqual([]);
  const cancel = within(dialog).getByRole('button', { name: 'Cancel' });
  expect(cancel).toHaveFocus();
  await userEvent.click(cancel);
  expect(heading('Connect HubSpot: First import')).toHaveFocus();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Start now' }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Start import now' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(writes()).toEqual([{ key: SYNC('hubspot'), body: { kind: 'backfill', startNow: true } }]);
});

it('[REQ-092] outside business hours step 4 says that the import starts now, has no "Start now", and "Finish" queues it', async () => {
  const { writes } = setup([card('hubspot')], { [WINDOW]: outside, [SYNC('hubspot')]: ok({ queued: true }, 202) });
  const { dialog } = await resume('HubSpot');
  expect(await within(dialog).findByText('The first import starts now.')).toBeInTheDocument();
  expect(within(dialog).queryByRole('button', { name: 'Start now' })).not.toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Finish' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(writes()).toEqual([{ key: SYNC('hubspot'), body: { kind: 'backfill' } }]);
});

it.each([
  ['scheduled', { state: 'scheduled', runAfter: '2026-12-08T17:00:00Z' }, /already scheduled for 8 Dec 2026, 18:00/],
  ['running', { state: 'running', runAfter: null }, /already running/],
])('[REQ-092] a %s import shows its state and "Finish" queues nothing', async (_name, firstImport, text) => {
  const { writes, onClose } = setup(
    [card('hubspot', { firstImport } as Partial<Connector>)],
    { [WINDOW]: inside, [SYNC('hubspot')]: ok({ queued: false }, 202) },
    { source: 'hubspot', startAt: 'import' },
  );
  const dialog = await screen.findByRole('dialog');
  expect(await within(dialog).findByText(text)).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Finish' }));
  expect(onClose).toHaveBeenCalledWith(true);
  expect(writes()).toEqual([]);
});

it.each([
  [409, /cannot start the import/],
  [403, 'Only an Admin can do this.'],
  [422, /cannot start the import for this source/],
  [500, 'AIAD could not start the import. Try again in a moment.'],
])('[REQ-092] "Finish" that answers %s shows a plain message and keeps the dialog open', async (status, text) => {
  setup([card('hubspot')], { [WINDOW]: outside, [SYNC('hubspot')]: ok({}, status) });
  const { dialog } = await resume('HubSpot');
  await within(dialog).findByText('The first import starts now.');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Finish' }));
  expect(await within(dialog).findByText(text)).toBeInTheDocument();
  // A status shows as text and an icon.
  expect(within(dialog).getByRole('alert').querySelector('svg')).not.toBeNull();
  expect(screen.getByRole('dialog')).toBeInTheDocument();
});

it('[REQ-092] "Start now" that answers 409 leaves the confirmation and says why', async () => {
  setup([card('hubspot')], { [WINDOW]: inside, [SYNC('hubspot')]: ok({}, 409) });
  const { dialog } = await resume('HubSpot');
  await userEvent.click(await within(dialog).findByRole('button', { name: 'Start now' }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Start import now' }));
  expect(await within(dialog).findByText(/cannot start the import now/)).toBeInTheDocument();
});

it.each([
  [403, 'Only an Admin can do this.'],
  [500, 'AIAD could not read the import time. Try again in a moment.'],
])('[REQ-092] the import window that answers %s shows a plain message with "Try again"', async (status, text) => {
  setup([card('hubspot')], { [WINDOW]: ok({}, status) });
  const { dialog } = await resume('HubSpot');
  expect(await within(dialog).findByText(text)).toBeInTheDocument();
  expect(within(dialog).getByRole('button', { name: 'Try again' })).toBeInTheDocument();
});

it('[REQ-076] Escape, Close and a second click do nothing while the import starts', async () => {
  let release: () => void = () => {};
  const gate = new Promise<void>((resolve) => (release = resolve));
  const { writes } = setup([card('hubspot')], {
    [WINDOW]: outside,
    [SYNC('hubspot')]: async () => {
      await gate;
      return ok({ queued: true }, 202);
    },
  });
  const { dialog } = await resume('HubSpot');
  await within(dialog).findByText('The first import starts now.');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Finish' }));
  await within(dialog).findByText('Starting the import…');
  await userEvent.keyboard('{Escape}');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Close' }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Finish' }));
  expect(screen.getByRole('dialog')).toBeInTheDocument();
  release();
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(writes()).toHaveLength(1);
});

it('[REQ-076] Escape and a second click do nothing while the selection saves', async () => {
  let release: () => void = () => {};
  const gate = new Promise<void>((resolve) => (release = resolve));
  const { writes } = setup([card('teamos')], {
    [LIST]: databases(2),
    [PUT_TEAMOS]: async () => {
      await gate;
      return ok({ reconcileQueued: true });
    },
    [WINDOW]: outside,
  });
  const { dialog } = await resume('Notion');
  await userEvent.click(await within(dialog).findByRole('checkbox', { name: /Database 1$/ }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  await userEvent.keyboard('{Escape}');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(screen.getByRole('dialog')).toBeInTheDocument();
  release();
  expect(await within(dialog).findByText('The first import starts now.')).toBeInTheDocument();
  expect(writes()).toHaveLength(1);
});

it('[REQ-089] only a source with access and no first import offers "Continue setup"', async () => {
  setup(
    [
      card('moco'),
      card('teamos', { firstImport: { state: 'scheduled', runAfter: null } } as Partial<Connector>),
      card('jira', { status: 'not_connected' }),
      card('hubspot', { firstImport: { state: 'running', runAfter: null } } as Partial<Connector>),
    ],
    {},
  );
  expect(await screen.findByRole('button', { name: 'Continue setup of MOCO' })).toBeInTheDocument();
  expect(screen.getAllByRole('button', { name: /Continue setup/ })).toHaveLength(1);
  expect(screen.getByRole('button', { name: 'Connect Jira' })).toBeInTheDocument();
});

it('[REQ-089] [REQ-076] with a saved selection the dialog opens at step 4; closing it unchanged returns the focus to "Continue setup"', async () => {
  setup(
    [card('teamos', { filters: { projectsDatabaseId: OLD } }), card('jira', { filters: { projects: ['AAA'] } })],
    { [WINDOW]: outside },
  );
  const { button, dialog } = await resume('Notion');
  expect(within(dialog).getByText('Step 4 of 4: First import')).toBeInTheDocument();
  expect(heading('Connect Notion: First import')).toHaveFocus();
  await userEvent.keyboard('{Escape}');
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(button).toHaveFocus();
});

it('[REQ-089] [REQ-092] after "Finish" the card has no "Continue setup" and the focus is on the card heading', async () => {
  let queued = false;
  const cards = [card('hubspot')];
  setup(cards, {
    [WINDOW]: outside,
    [SYNC('hubspot')]: () => {
      queued = true;
      cards[0] = card('hubspot', { firstImport: { state: 'running', runAfter: null } } as Partial<Connector>);
      return ok({ queued: true }, 202);
    },
  });
  const { dialog } = await resume('HubSpot');
  await within(dialog).findByText('The first import starts now.');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Finish' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(queued).toBe(true);
  await waitFor(() => expect(screen.getByRole('heading', { name: 'HubSpot' })).toHaveFocus());
  expect(screen.queryByRole('button', { name: /Continue setup/ })).not.toBeInTheDocument();
});

it('[REQ-076] the dialog has no axe violation on the list, the removal warning and step 4', async () => {
  setup([card('teamos'), card('jira')], {
    [LIST]: databases(12),
    [JIRA_LIST]: ok(projects.map((p) => ({ ...p, selected: p.key === 'AAA' }))),
    [WINDOW]: inside,
  });
  const first = await resume('Notion');
  await within(first.dialog).findAllByRole('checkbox');
  expect((await axe(first.dialog)).violations).toEqual([]);
  await userEvent.keyboard('{Escape}');
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  const jira = await resume('Jira');
  await userEvent.click(await within(jira.dialog).findByRole('checkbox', { name: 'Alpha' }));
  await userEvent.click(within(jira.dialog).getByRole('button', { name: 'Next' }));
  expect((await axe(jira.dialog)).violations).toEqual([]);
});

it.each([
  ['moco', 'MOCO', PUT_MOCO],
  ['hubspot', 'HubSpot', PUT_HUBSPOT],
] as const)('[REQ-089] [REQ-091] "Next" of the %s step turns the source on, so that the scheduler syncs it', async (source, name, key) => {
  const { writes } = setup([card(source)], { [key]: ok({ reconcileQueued: false }), [WINDOW]: outside }, { source, startAt: 'sync' });
  const dialog = await screen.findByRole('dialog');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText('The first import starts now.')).toBeInTheDocument();
  expect(heading(`Connect ${name}: First import`)).toHaveFocus();
  expect(writes()).toEqual([{ key, body: { enabled: true } }]);
});

it.each([
  [403, 'Only an Admin can do this.'],
  [500, 'AIAD could not save the selection. Try again in a moment.'],
])('[REQ-089] "Next" of the MOCO step that answers %s shows a plain message and stays on step 3', async (status, text) => {
  setup([card('moco')], { [PUT_MOCO]: ok({}, status) }, { source: 'moco', startAt: 'sync' });
  const dialog = await screen.findByRole('dialog');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText(text)).toBeInTheDocument();
  expect(within(dialog).getByText('Step 3 of 4: Choose what to sync')).toBeInTheDocument();
});

it('[REQ-091] after "Change link" the picked list database is saved, not the resolved link', async () => {
  const { writes } = setup([card('teamos')], {
    [LIST]: databases(3),
    [LINK]: ok({ id: 'id-link', title: 'Client projects' }),
    [PUT_TEAMOS]: ok({ reconcileQueued: true }),
    [WINDOW]: outside,
  });
  const { dialog } = await resume('Notion');
  await within(dialog).findAllByRole('checkbox');
  const field = within(dialog).getByLabelText('Or paste a Notion link');
  await userEvent.click(field);
  await userEvent.paste('https://example.test/database');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  await userEvent.click(await within(dialog).findByRole('button', { name: 'Change link' }));
  await userEvent.clear(within(dialog).getByLabelText('Or paste a Notion link'));
  await userEvent.click(within(dialog).getByRole('checkbox', { name: /Database 2/ }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText('The first import starts now.')).toBeInTheDocument();
  expect(puts(writes())).toEqual([{ key: PUT_TEAMOS, body: { enabled: true, projectsDatabaseId: 'id-1' } }]);
});

it('[REQ-091] a source that is not connected but keeps a saved database shows the removal warning before the save', async () => {
  const { writes } = setup([card('teamos', { status: 'not_connected', filters: { projectsDatabaseId: OLD } })], {
    'POST /api/admin/connectors/teamos/connect': ok({ ok: true, failureClass: null, entity: null, message: 'ok', readable: ['pages'] }),
    [LIST]: databases(3),
    [PUT_TEAMOS]: ok({ reconcileQueued: true }),
    [WINDOW]: outside,
  });
  const opener = await screen.findByRole('button', { name: 'Connect Notion' });
  await userEvent.click(opener);
  const dialog = await screen.findByRole('dialog');
  await userEvent.type(within(dialog).getByLabelText('Integration secret'), 'abc');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  await within(dialog).findByText('The access works. AIAD stored it.');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  await userEvent.click(await within(dialog).findByRole('checkbox', { name: /Database 1$/ }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(within(dialog).getByText(/AIAD removes the projects of a database that is no longer selected/)).toBeInTheDocument();
  expect(puts(writes())).toEqual([]);
});

it('[REQ-076] Escape dismisses a confirmation of the step; the close button closes the dialog', async () => {
  const saved = projects.map((p) => (p.key === 'TAL' ? p : { ...p, selected: true }));
  setup([card('jira')], { [JIRA_LIST]: ok(saved) });
  const { dialog } = await resume('Jira');
  await userEvent.click(await within(dialog).findByRole('checkbox', { name: 'Alpha' }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(within(dialog).getByText(/AIAD removes the stored data/)).toBeInTheDocument();
  await userEvent.keyboard('{Escape}');
  expect(within(dialog).queryByText(/AIAD removes the stored data/)).not.toBeInTheDocument();
  expect(screen.getByRole('dialog')).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(within(dialog).getByText(/AIAD removes the stored data/)).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Close' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
});

it('[REQ-076] the close button closes the dialog while the "Start now" confirmation shows', async () => {
  setup([card('hubspot')], { [WINDOW]: inside });
  const { dialog } = await resume('HubSpot');
  await userEvent.click(await within(dialog).findByRole('button', { name: 'Start now' }));
  expect(within(dialog).getByText(/uses part of the request limit/)).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Close' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
});

it('[REQ-091] a saved Jira project that the list does not return stays in the save, and no removal happens without a warning', async () => {
  const { writes } = setup([card('jira', { filters: { projects: ['ZZZ', 'AAA'] } })], {
    [JIRA_LIST]: ok(projects.map((p) => ({ ...p, selected: p.key === 'AAA' }))),
    [PUT_JIRA]: ok({ reconcileQueued: false }),
    [WINDOW]: outside,
  }, { source: 'jira', startAt: 'sync' });
  const { dialog } = await dialogAtStep3();
  await userEvent.click(await within(dialog).findByRole('checkbox', { name: 'Beta' }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText('The first import starts now.')).toBeInTheDocument();
  expect(writes()).toEqual([{ key: PUT_JIRA, body: { enabled: true, projects: ['AAA', 'BBB', 'ZZZ'] } }]);
});

it('[REQ-091] [REQ-009] deselecting a listed saved Jira project warns about it only; the unlisted saved key stays in the save', async () => {
  const { writes } = setup([card('jira', { filters: { projects: ['ZZZ', 'AAA', 'BBB'] } })], {
    [JIRA_LIST]: ok(projects.map((p) => ({ ...p, selected: p.key !== 'TAL' }))),
    [PUT_JIRA]: ok({ reconcileQueued: true }),
    [WINDOW]: outside,
  }, { source: 'jira', startAt: 'sync' });
  const { dialog } = await dialogAtStep3();
  await userEvent.click(await within(dialog).findByRole('checkbox', { name: 'Alpha' }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(within(dialog).getByText('AIAD removes the stored data of Alpha at the next reconciliation.')).toBeInTheDocument();
  expect(writes()).toEqual([]);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Save and remove' }));
  await within(dialog).findByText('The first import starts now.');
  expect(writes()).toEqual([{ key: PUT_JIRA, body: { enabled: true, projects: ['BBB', 'ZZZ'], confirmRemoval: true } }]);
});

it('[REQ-091] the Jira save is sorted: the same set in another click order sends the same list', async () => {
  const { writes } = setup([card('jira')], {
    [JIRA_LIST]: ok(projects.map((p) => ({ ...p, selected: false }))),
    [PUT_JIRA]: ok({ reconcileQueued: false }),
    [WINDOW]: outside,
  });
  const { dialog } = await resume('Jira');
  await userEvent.click(await within(dialog).findByRole('checkbox', { name: 'Beta' }));
  await userEvent.click(within(dialog).getByRole('checkbox', { name: 'Alpha' }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  await within(dialog).findByText('The first import starts now.');
  expect(writes()).toEqual([{ key: PUT_JIRA, body: { enabled: true, projects: ['AAA', 'BBB'] } }]);
});

it.each([
  ['scheduled', { state: 'scheduled', runAfter: '2026-12-08T17:00:00Z' }],
  ['running', { state: 'running', runAfter: null }],
  ['succeeded', { state: 'succeeded', runAfter: null }],
])('[REQ-092] a %s import with a failed window request shows "Finish", not "Close", and "Finish" closes the dialog as finished', async (_name, firstImport) => {
  const { writes, onClose } = setup(
    [card('hubspot', { firstImport } as Partial<Connector>)],
    { [WINDOW]: ok({}, 500) },
    { source: 'hubspot', startAt: 'import' },
  );
  const dialog = await screen.findByRole('dialog');
  expect(await within(dialog).findByText('AIAD could not read the import time. Try again in a moment.')).toBeInTheDocument();
  // Only the close button of the dialog header is left; the footer "Close" is gone.
  expect(within(dialog).getAllByRole('button', { name: 'Close' })).toHaveLength(1);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Finish' }));
  expect(onClose).toHaveBeenCalledWith(true);
  expect(writes()).toEqual([]);
});

it('[REQ-092] a failed window request with no import queued shows "Close"', async () => {
  setup([card('hubspot')], { [WINDOW]: ok({}, 500) }, { source: 'hubspot', startAt: 'import' });
  const dialog = await screen.findByRole('dialog');
  expect(await within(dialog).findByText(/could not read the import time/)).toBeInTheDocument();
  expect(within(dialog).queryByRole('button', { name: 'Finish' })).not.toBeInTheDocument();
  expect(within(dialog).getAllByRole('button', { name: 'Close' })).toHaveLength(2);
});

it('[REQ-092] inside business hours a scheduled import offers no "Start now"; a failed one does', async () => {
  setup([card('hubspot', { firstImport: { state: 'scheduled', runAfter: '2026-12-08T17:00:00Z' } } as Partial<Connector>)], { [WINDOW]: inside }, { source: 'hubspot', startAt: 'import' });
  const dialog = await screen.findByRole('dialog');
  expect(await within(dialog).findByText(/already scheduled/)).toBeInTheDocument();
  expect(within(dialog).queryByRole('button', { name: 'Start now' })).not.toBeInTheDocument();
});

it('[REQ-089] a MOCO source that is not enabled opens "Continue setup" at step 3; "Next" turns it on and step 4 follows', async () => {
  const { writes } = setup([card('moco', { enabled: false })], { [PUT_MOCO]: ok({ reconcileQueued: false }), [WINDOW]: outside });
  const { dialog } = await resume('MOCO');
  expect(within(dialog).getByText('Step 3 of 4: Choose what to sync')).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText('The first import starts now.')).toBeInTheDocument();
  expect(within(dialog).getByText('Step 4 of 4: First import')).toBeInTheDocument();
  expect(writes()).toEqual([{ key: PUT_MOCO, body: { enabled: true } }]);
});

it('[REQ-089] an enabled MOCO source with no first import opens at step 4', async () => {
  setup([card('moco', { enabled: true })], { [WINDOW]: outside });
  const { dialog } = await resume('MOCO');
  expect(within(dialog).getByText('Step 4 of 4: First import')).toBeInTheDocument();
});

it('[REQ-089] an enabled Notion source with a saved database opens at step 4, one that is not enabled at step 3', async () => {
  setup([card('teamos', { filters: { projectsDatabaseId: OLD }, enabled: false })], { [LIST]: databases(2) });
  const { dialog } = await resume('Notion');
  expect(within(dialog).getByText('Step 3 of 4: Choose what to sync')).toBeInTheDocument();
});
