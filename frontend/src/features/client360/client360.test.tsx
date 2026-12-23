import { cleanup, configure, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { axe } from 'jest-axe';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';

// Every wait in this file gets 5 s.
configure({ asyncUtilTimeout: 5000 });

// What the at-risk API answers in this file (null: a server error); a test changes it, afterEach resets it.
let flagged: unknown[] | null | 'never' = [];
afterEach(() => {
  vi.unstubAllGlobals();
  flagged = [];
});

const none = { status: 'no_linked_record' };
const full = {
  clientId: 'c1',
  name: 'Acme Test GmbH',
  links: [
    { source: 'moco', sourceId: 'm-1', name: 'Acme MOCO' },
    { source: 'teamos', sourceId: 't-1', name: null },
  ],
  hours: {
    status: 'ok',
    total: 12.5,
    persons: [{ personId: 'p1', name: 'Ada Example', hours: 12.5 }],
  },
  deals: {
    status: 'ok',
    deals: [
      {
        id: 'd1',
        name: 'Renewal',
        stage: 'Proposal',
        amount: 5000,
        currency: 'EUR',
        closeDate: '2026-12-31',
      },
    ],
  },
  delivery: {
    status: 'ok',
    projects: [
      {
        projectId: 'j1',
        name: 'Portal',
        openIssues: 9,
        overdueIssues: 2,
        overdueShare: 0.22,
        sprintCompletion: null,
        openBugs: 3,
      },
    ],
  },
  teamos: {
    status: 'ok',
    projects: [
      {
        projectId: 'p1',
        name: 'Portal',
        status: 'Active',
        url: 'https://www.notion.so/example-portal',
        lastEditedAt: '2026-11-20T10:00:00Z',
        startDate: '2026-03-01',
        links: {
          prd: 'https://example.com/prd',
          figma: 'javascript:alert(1)',
          githubBackend: 'https://github.com/example-org/backend',
          teamsChannel: 'ftp://example.com/channel',
        },
      },
      {
        projectId: 'p2',
        name: 'Mobile App',
        status: 'Planned',
        url: null,
        lastEditedAt: null,
        startDate: null,
        links: {},
      },
    ],
  },
};

const on = (...sources: string[]) =>
  sources.map((source) => ({ source, lastSuccessAt: null, status: 'ok', message: '' }));
const jiraOn = on('jira', 'hubspot');

function open(body: unknown, status = 200, freshness: unknown = jiraOn) {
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
      if (path === '/api/freshness') {
        if (typeof freshness === 'function') return freshness();
        return freshness ? Response.json(freshness) : new Response(null, { status: 500 });
      }
      if (path === '/api/projects/at-risk') {
        if (flagged === null) return new Response(null, { status: 500 });
        if (flagged === 'never') return new Promise<Response>(() => {});
        return Response.json({ projects: flagged });
      }
      if (path === '/api/clients/c1/360') return typeof body === 'function' ? body() : Response.json(body, { status });
      return new Response(null, { status: 404 });
    }),
  );
  const router = makeRouter(createMemoryHistory({ initialEntries: ['/clients/c1'] }));
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

const sourceBadges = () =>
  within(screen.getByRole('list', { name: 'Linked sources' }))
    .getAllByRole('listitem')
    .map((li) => li.textContent);
const facts = () => screen.getByRole('group', { name: 'Key figures' });
const factLabels = () =>
  within(facts())
    .getAllByRole('term')
    .map((t) => t.textContent);
const fact = (label: string) => within(facts()).getByText(label).parentElement as HTMLElement;

it('[REQ-030] [REQ-076] a fully linked client shows the key figures and every section, and passes axe', async () => {
  const { container } = open(full);
  expect(await screen.findByRole('heading', { level: 1, name: 'Acme Test GmbH' })).toBeInTheDocument();
  expect(sourceBadges()).toEqual(['Notion: linked · t-1', 'Jira: linked', 'HubSpot: linked']);
  expect(factLabels()).toEqual(['Projects', 'Last update', 'Open deals', 'Delivery health']);
  expect(fact('Projects')).toHaveTextContent('Projects21 Active · 1 Planned');
  expect(fact('Last update')).toHaveTextContent('Last update20 Nov 2026Portal');
  expect(fact('Open deals')).toHaveTextContent('Open deals15,000 EUR');
  expect(fact('Delivery health')).toHaveTextContent('Delivery health2HealthyOverdue issues');
  expect(screen.getByText('Renewal')).toBeInTheDocument();
  expect(screen.getByText('22%')).toBeInTheDocument();
  const projects = screen.getByRole('region', { name: 'Projects' });
  expect(within(projects).getByRole('heading', { level: 2, name: 'Projects' })).toBeInTheDocument();
  expect(within(projects).getByText('2 from Notion')).toBeInTheDocument();
  expect(within(projects).getAllByRole('heading', { level: 3 }).map((h) => h.textContent)).toEqual(['Portal', 'Mobile App']);
  const teamos = within(projects).getByRole('link', { name: 'Open in Notion: Portal (new tab)' });
  expect(teamos).toHaveTextContent('Open in Notion');
  expect(teamos).toHaveAttribute('href', 'https://www.notion.so/example-portal');
  expect(teamos).toHaveAttribute('target', '_blank');
  expect(teamos).toHaveAttribute('rel', 'noopener noreferrer');
  expect(within(projects).queryByRole('link', { name: /Mobile App/ })).not.toBeInTheDocument();
  expect(within(projects).getByText('Active')).toHaveTextContent('Status: Active');
  expect(within(projects).getByText('Planned')).toHaveTextContent('Status: Planned');
  expect(within(projects).getByText('Last edited 20 Nov 2026')).toBeInTheDocument();
  expect(within(projects).getByText('Started 1 Mar 2026')).toBeInTheDocument();
  expect(within(projects).getAllByText(/^Started /)).toHaveLength(1);
  expect((await axe(container)).violations).toEqual([]);
});

// One open, overdue task is in both projects: the rows add up to 6 and 2, the totals say 5 and 1.
const asanaTasks = {
  status: 'ok',
  totals: { openTasks: 5, overdueTasks: 1 },
  projects: [
    { projectId: 'a1', name: 'Asana Alpha', openTasks: 4, overdueTasks: 1, completedTasks: 7 },
    { projectId: 'a2', name: 'Asana Beta', openTasks: 2, overdueTasks: 1, completedTasks: 0 },
  ],
};

it('[REQ-030] [REQ-098] with Asana connected the page shows the task counts of each linked Asana project', async () => {
  const links = [...full.links, { source: 'asana', sourceId: 'as-1', name: 'Asana Alpha' }];
  const { container } = open({ ...full, links, tasks: asanaTasks }, 200, on('jira', 'hubspot', 'asana'));
  await screen.findByRole('heading', { level: 1, name: 'Acme Test GmbH' });
  expect(sourceBadges()).toEqual(['Notion: linked · t-1', 'Jira: linked', 'HubSpot: linked', 'Asana: linked · Asana Alpha']);
  expect(factLabels()).toEqual(['Projects', 'Last update', 'Open deals', 'Delivery health', 'Open tasks']);
  expect(fact('Open tasks')).toHaveTextContent('Open tasks51 overdue');
  const section = screen.getByRole('region', { name: 'Asana tasks' });
  const rows = within(section).getAllByRole('row').map((r) => r.textContent);
  expect(rows).toEqual(['ProjectOpen tasksOverdueCompleted', 'Asana Alpha417', 'Asana Beta210']);
  expect((await axe(container)).violations).toEqual([]);
});

it('[REQ-030] with Asana connected and no linked Asana project the part says "no linked record"', async () => {
  // An older response has no tasks field: the page reads it as no linked record.
  open(full, 200, on('jira', 'hubspot', 'asana'));
  const section = await screen.findByRole('region', { name: 'Asana tasks' });
  expect(within(section).getByText('No linked record')).toBeInTheDocument();
  expect(sourceBadges()).toContain('Asana: no linked record');
  expect(fact('Open tasks')).toHaveTextContent('Open tasks–No linked record');
});

it('[REQ-030] without an enabled Asana connector the page hides every Asana part', async () => {
  const links = [...full.links, { source: 'asana', sourceId: 'as-1', name: 'Asana Alpha' }];
  open({ ...full, links, tasks: asanaTasks });
  await screen.findByRole('region', { name: 'Jira delivery health' });
  expect(screen.queryByText(/Asana/)).not.toBeInTheDocument();
  expect(factLabels()).toEqual(['Projects', 'Last update', 'Open deals', 'Delivery health']);
});

it('[REQ-030] the page shows no MOCO part and no list of source records', async () => {
  open({ ...full, links: [...full.links, { source: 'moco', sourceId: 'm-2', name: null }] });
  await screen.findByRole('heading', { level: 1, name: 'Acme Test GmbH' });
  const main = screen.getByRole('main');
  expect(main).not.toHaveTextContent(/MOCO|Hours|Ada Example|m-1|m-2|Source records|Linked records/);
  expect(within(main).queryByRole('img')).not.toBeInTheDocument(); // no hours chart
});

it('[REQ-030] [REQ-076] a section without a linked record says "no linked record"', async () => {
  const { container } = open({
    ...full,
    hours: none,
    deals: none,
    delivery: none,
    teamos: none,
    links: [],
  });
  expect(await screen.findByText('No source record is linked to this client yet.')).toBeInTheDocument();
  expect(sourceBadges()).toEqual(['Notion: no linked record', 'Jira: no linked record', 'HubSpot: no linked record']);
  expect(fact('Projects')).toHaveTextContent('Projects–No linked record');
  for (const title of ['Projects', 'Open deals (HubSpot)', 'Jira delivery health']) {
    const section = screen.getByRole('region', { name: title });
    expect(within(section).getByText('No linked record')).toBeInTheDocument();
  }
  expect((await axe(container)).violations).toEqual([]);
});

it('[REQ-030] an unknown client shows a clear message', async () => {
  open({ title: 'Not found' }, 404);
  expect(await within(await screen.findByRole('main')).findByRole('alert')).toHaveTextContent('This client does not exist.');
});

it('[REQ-030] a server error shows the load failure message', async () => {
  open({}, 500);
  expect(await within(await screen.findByRole('main')).findByRole('alert')).toHaveTextContent('Could not load this client');
});

it('[REQ-030] without an enabled Jira connector the page hides every Jira part', async () => {
  open(full, 200, on('moco', 'hubspot'));
  await screen.findByRole('heading', { level: 1, name: 'Acme Test GmbH' });
  await screen.findByRole('region', { name: 'Open deals (HubSpot)' });
  expect(screen.queryByText(/Jira/)).not.toBeInTheDocument();
  expect(screen.queryByText('Delivery health')).not.toBeInTheDocument();
  expect(factLabels()).toEqual(['Projects', 'Last update', 'Open deals']);
});

it('[REQ-030] without an enabled HubSpot connector the page hides every Deals part', async () => {
  open(full, 200, on('jira'));
  await screen.findByRole('region', { name: 'Jira delivery health' });
  expect(screen.queryByText(/HubSpot/)).not.toBeInTheDocument();
  expect(screen.queryByText('Open deals')).not.toBeInTheDocument();
  expect(sourceBadges()).toEqual(['Notion: linked · t-1', 'Jira: linked']);
});

it('[REQ-030] without Jira and HubSpot the header shows only the Notion badge and the Notion figures', async () => {
  const links = [...full.links, { source: 'hubspot', sourceId: 'h-1', name: 'Acme HS' }];
  open({ ...full, links }, 200, on('moco'));
  await screen.findByRole('region', { name: 'Projects' });
  expect(factLabels()).toEqual(['Projects', 'Last update']);
  expect(sourceBadges()).toEqual(['Notion: linked · t-1']);
});

it('[REQ-030] several records per source: the badge counts them', async () => {
  const links = [
    { source: 'teamos', sourceId: 't-1', name: 'Acme' },
    { source: 'teamos', sourceId: 't-2', name: null },
    { source: 'jira', sourceId: 'j-1', name: 'ACME' },
  ];
  open({ ...full, links });
  await screen.findByRole('heading', { level: 1, name: 'Acme Test GmbH' });
  expect(sourceBadges()).toEqual(['Notion: linked · 2 records', 'Jira: linked · ACME', 'HubSpot: linked']);
});

it('[REQ-030] the People figure counts each team member once across the projects', async () => {
  const member = (name: string | null) => ({ role: 'Developer', name, responsibilities: null });
  const p = (id: string, team: unknown[]) => ({ projectId: id, name: id, status: null, url: null, lastEditedAt: null, team });
  const projects = [p('a', [member('Ada Example'), member('Grace Example')]), p('b', [member('Ada Example'), member(' '), member(null)])];
  open({ ...full, teamos: { status: 'ok', projects } });
  await screen.findByRole('region', { name: 'Projects' });
  expect(fact('People')).toHaveTextContent('People2In the project teams');
  expect(factLabels()).not.toContain('Last update'); // no project has an edit date
});

it('[REQ-030] the Jira parts stay hidden while the freshness call is pending', async () => {
  let release: (r: Response) => void = () => {};
  const pending = new Promise<Response>((r) => (release = r));
  open(full, 200, () => pending);
  await waitFor(() => expect(within(screen.getByRole('main')).getByRole('status')).toBeInTheDocument());
  expect(screen.queryByText(/Jira|HubSpot|Open deals/)).not.toBeInTheDocument();
  release(Response.json(jiraOn));
  expect(await screen.findByRole('region', { name: 'Jira delivery health' })).toBeInTheDocument();
});

it('[REQ-030] empty deals and delivery tables show "No data"', async () => {
  open({ ...full, deals: { status: 'ok', deals: [] }, delivery: { status: 'ok', projects: [] } });
  for (const title of ['Open deals (HubSpot)', 'Jira delivery health']) {
    const section = await screen.findByRole('region', { name: title });
    expect(within(section).getByText('No data')).toBeInTheDocument();
    expect(within(section).queryByRole('table')).not.toBeInTheDocument();
  }
});

it('[REQ-030] Retry shows loading while the client is fetched again', async () => {
  let release: (r: Response) => void = () => {};
  let calls = 0;
  open(() => (++calls === 1 ? Response.json({}, { status: 500 }) : new Promise<Response>((r) => (release = r))));
  await userEvent.click(await screen.findByRole('button', { name: 'Retry' }));
  await waitFor(() => expect(within(screen.getByRole('main')).getByRole('status')).toBeInTheDocument());
  expect(screen.queryByRole('button', { name: 'Retry' })).not.toBeInTheDocument();
  release(Response.json(full));
  expect(await screen.findByRole('heading', { level: 1, name: 'Acme Test GmbH' })).toBeInTheDocument();
});

it('[REQ-030] Retry loads the client again after a server error', async () => {
  let calls = 0;
  open(() => (++calls === 1 ? Response.json({}, { status: 500 }) : Response.json(full)));
  await userEvent.click(await screen.findByRole('button', { name: 'Retry' }));
  expect(await screen.findByRole('heading', { level: 1, name: 'Acme Test GmbH' })).toBeInTheDocument();
});

const project = (overdueShare: number | null, sprintCompletion: number | null) => ({
  delivery: {
    status: 'ok',
    projects: [
      { projectId: 'j', name: 'P', openIssues: 1, overdueIssues: 1, overdueShare, sprintCompletion, openBugs: 0 },
    ],
  },
});

const flag = (projectId: string) => ({
  projectId,
  projectName: 'P',
  rules: [{ rule: 'overdue_issues', text: 'Rule text.', measuredPercent: 30, thresholdPercent: 20 }],
});

it.each([
  ['a project in the at-risk list gives At risk', [flag('j')], 'At risk'],
  ['no flagged project gives Healthy', [], 'Healthy'],
  ['a flag of another client does not count', [flag('other')], 'Healthy'],
])('[REQ-032] delivery health follows the at-risk flags: %s', async (_name, flags, word) => {
  flagged = flags;
  open({ ...full, ...project(0.1, 0.9) });
  const card = (await screen.findByText('Delivery health')).parentElement as HTMLElement;
  expect(within(card).getByText(word)).toBeInTheDocument();
});

it('[REQ-030] delivery health with no projects shows no word', async () => {
  open({ ...full, delivery: { status: 'ok', projects: [] } });
  const card = (await screen.findByText('Delivery health')).parentElement as HTMLElement;
  expect(within(card).queryByText(/Healthy|At risk/)).not.toBeInTheDocument();
  expect(within(card).getByText('No projects yet')).toBeInTheDocument();
});

it('[REQ-030] a failed freshness call hides the Jira and HubSpot parts', async () => {
  open({ ...full, links: [...full.links, { source: 'hubspot', sourceId: 'h-1', name: 'Acme HS' }] }, 200, null);
  await screen.findByRole('region', { name: 'Projects' });
  expect(screen.queryByText(/Jira|HubSpot|Open deals|Acme HS/)).not.toBeInTheDocument();
  expect(factLabels()).toEqual(['Projects', 'Last update']);
});

it('[REQ-030] a 422 for the client id shows the not-found message', async () => {
  open({}, 422);
  expect(await within(await screen.findByRole('main')).findByRole('alert')).toHaveTextContent('This client does not exist.');
});

it('[REQ-030] a linked Notion client without projects shows the empty-state text', async () => {
  const { container } = open({ ...full, teamos: { status: 'ok', projects: [] } });
  const card = await screen.findByRole('region', { name: 'Projects' });
  expect(card).toHaveTextContent(
    'No Notion project names this client yet. A project shows here when the Client property of its row in the Notion projects database names this client.',
  );
  expect(within(card).queryByRole('list')).toBeNull();
  expect(fact('Projects')).toHaveTextContent('Projects0No projects yet');
  expect((await axe(container)).violations).toEqual([]);
});

it('[REQ-030] the Projects figure counts per status, sorted by count then name, and a null status is "No status"', async () => {
  const p = (id: string, status: string | null) => ({ projectId: id, name: id, status, url: null, lastEditedAt: null, startDate: null, links: {} });
  const projects = [p('a', 'Planned'), p('b', null), p('c', 'Active'), p('d', 'Planned')];
  open({ ...full, teamos: { status: 'ok', projects } });
  await screen.findByRole('region', { name: 'Projects' });
  expect(fact('Projects')).toHaveTextContent('Projects42 Planned · 1 Active · 1 No status');
});

it('[REQ-030] one project reads "1 from Notion" and a project without status shows no badge', async () => {
  const solo = { projectId: 'a', name: 'Solo', status: null, url: null, lastEditedAt: null, startDate: null, links: {} };
  open({ ...full, teamos: { status: 'ok', projects: [solo] } });
  const projects = await screen.findByRole('region', { name: 'Projects' });
  expect(within(projects).getByText('1 from Notion')).toBeInTheDocument();
  expect(projects).not.toHaveTextContent(/Status:/);
});

it('[REQ-030] the status badge keeps the status word of Notion', async () => {
  const p = (status: string) => ({ projectId: status, name: status, status, url: null, lastEditedAt: null });
  const statuses = ['In progress', 'Done', 'On hold', 'Backlog'];
  open({ ...full, teamos: { status: 'ok', projects: statuses.map(p) } });
  const projects = await screen.findByRole('region', { name: 'Projects' });
  for (const status of statuses)
    expect(within(projects).getByText(status, { selector: 'span' })).toHaveTextContent(`Status: ${status}`);
});

it('[REQ-030] a Notion project with a non-http URL shows the plain name, not a link', async () => {
  open({
    ...full,
    teamos: {
      status: 'ok',
      projects: [{ projectId: 'p3', name: 'Bad page', status: null, url: 'javascript:alert(1)', lastEditedAt: null, startDate: null, links: {} }],
    },
  });
  expect(await screen.findByRole('heading', { level: 3, name: 'Bad page' })).toBeInTheDocument();
  expect(screen.queryByRole('link', { name: /Bad page/ })).not.toBeInTheDocument();
});

test('[REQ-030] [REQ-005] a project card shows one labelled new-tab link per http(s) URL and none for the rest', async () => {
  open(full);
  const projects = await screen.findByRole('region', { name: 'Projects' });
  const links = within(projects).getByRole('list', { name: 'Links of Portal' });
  expect(within(links).getAllByRole('link').map((a) => a.textContent)).toEqual(['PRD', 'GitHub backend']);
  const prd = within(links).getByRole('link', { name: 'Open PRD of Portal (new tab)' });
  expect(prd).toHaveAttribute('href', 'https://example.com/prd');
  expect(prd).toHaveAttribute('target', '_blank');
  expect(prd).toHaveAttribute('rel', 'noopener noreferrer');
  expect(within(projects).queryByRole('link', { name: /Figma|Teams channel/ })).not.toBeInTheDocument();
  expect(within(projects).queryByRole('list', { name: /Links of Mobile App/ })).not.toBeInTheDocument();
});

test('[REQ-030] a project without startDate and links still renders', async () => {
  const bare = { projectId: 'p9', name: 'Mobile App', status: 'Planned', url: null, lastEditedAt: null };
  open({ ...full, teamos: { status: 'ok', projects: [bare] } });
  const projects = await screen.findByRole('region', { name: 'Projects' });
  expect(within(projects).getByRole('heading', { level: 3, name: 'Mobile App' })).toBeInTheDocument();
  expect(within(projects).queryByText(/^Started /)).not.toBeInTheDocument();
  expect(within(projects).queryByRole('list')).not.toBeInTheDocument();
});

test('[REQ-030] [REQ-076] a line that starts with a dash shows as a list item, and a nested line gets an indent', async () => {
  const nested = { projectId: 'p8', name: 'Portal', status: null, url: null, lastEditedAt: null, successCriteria: 'Goals:\n- parent\n  - child' };
  open({ ...full, teamos: { status: 'ok', projects: [nested] } });
  const projects = await screen.findByRole('region', { name: 'Projects' });
  const items = within(projects).getAllByRole('listitem');
  expect(items.map((li) => li.textContent)).toEqual(['parent', 'child']);
  expect(items[0]).not.toHaveClass('pl-4');
  expect(items[1]).toHaveClass('pl-4');
  expect(within(projects).getByText('Goals:')).toHaveClass('whitespace-pre-wrap');
});

it('[REQ-032] a changed threshold changes the word: the new at-risk response flips Healthy to At risk', async () => {
  flagged = [];
  open({ ...full, ...project(0.25, null) });
  const card = (await screen.findByText('Delivery health')).parentElement as HTMLElement;
  expect(within(card).getByText('Healthy')).toBeInTheDocument();
  cleanup();
  flagged = [flag('j')];
  open({ ...full, ...project(0.25, null) });
  const again = (await screen.findByText('Delivery health')).parentElement as HTMLElement;
  expect(within(again).getByText('At risk')).toBeInTheDocument();
});

it('[REQ-032] a failed at-risk call shows an error line and no word', async () => {
  flagged = null;
  open({ ...full, ...project(0.9, 0.1) });
  const card = (await screen.findByText('Delivery health')).parentElement as HTMLElement;
  expect(within(card).queryByText(/Healthy|At risk/)).not.toBeInTheDocument();
  expect(await screen.findByText(/Could not load the at-risk flags/)).toBeInTheDocument();
});

it('[REQ-032] a client without Jira projects does not wait for the at-risk flags', async () => {
  flagged = 'never';
  open({ ...full, delivery: none });
  expect(await screen.findByRole('heading', { level: 1, name: 'Acme Test GmbH' })).toBeInTheDocument();
});

it('[REQ-032] a flagged project of the client shows the At risk badge with its rule text', async () => {
  flagged = [
    {
      projectId: 'j1',
      projectName: 'Portal',
      rules: [{ rule: 'overdue_issues', text: 'More than 20% of the open issues are overdue (22%: 2 of 9).', measuredPercent: 22, thresholdPercent: 20 }],
    },
    { projectId: 'other', projectName: 'Other client project', rules: [{ rule: 'sprint_completion', text: 'Other rule.', measuredPercent: 1, thresholdPercent: 70 }] },
  ];
  open(full);
  const list = await screen.findByRole('list', { name: 'Projects at risk' });
  expect(within(list).getByText('At risk')).toBeInTheDocument();
  expect(within(list).getByText(/More than 20% of the open issues are overdue/)).toBeInTheDocument();
  expect(within(list).queryByText('Other rule.')).not.toBeInTheDocument();
});
