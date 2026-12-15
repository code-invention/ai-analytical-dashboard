import { configure, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { axe } from 'jest-axe';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeAll, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';

// The first chart import loads ECharts (hundreds of modules). Under a busy machine it takes many seconds,
// so it gets its own budget here and the test waits then only for the render.
beforeAll(() => import('@/widgets/EChart'), 60_000);
// Every wait in this file gets 5 s. The chart wait of the axe test sets its own 12 s limit.
configure({ asyncUtilTimeout: 5000 });

// What the risk APIs answer in this file; a test changes them, afterEach resets them.
const defaultLimits = { overdueSharePercent: 20, sprintCompletionPercent: 70 };
let limits: unknown = defaultLimits;
let flagged: unknown[] = [];
afterEach(() => {
  vi.unstubAllGlobals();
  limits = defaultLimits;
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
      if (path === '/api/settings/risk-thresholds') return limits ? Response.json(limits) : new Response(null, { status: 500 });
      if (path === '/api/projects/at-risk') return Response.json({ projects: flagged });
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

// Slow by design: the chart wait below takes up to 12 s on a busy machine and axe then scans the full page,
// so only this test has a 20 s limit (the last argument). It is not a retry: every wait still has to pass.
it('[REQ-030] [REQ-076] a fully linked client shows every section and source links, and passes axe', async () => {
  const { container } = open(full);
  expect(await screen.findByRole('heading', { level: 1, name: 'Acme Test GmbH' })).toBeInTheDocument();
  expect(await screen.findByRole('img', { name: 'Bar chart: Hours per person chart' }, { timeout: 12000 })).toBeInTheDocument();
  expect(await screen.findByRole('list', { name: 'Linked sources' })).toHaveTextContent('Jira: linked');
  expect(screen.getByText(/MOCO: linked · Acme MOCO/)).toBeInTheDocument();
  expect(screen.getAllByText('Delivery health').length).toBeGreaterThan(0);
  expect(screen.getByText('Renewal')).toBeInTheDocument();
  expect(screen.getAllByText('Portal').length).toBeGreaterThan(0);
  expect(screen.getByText('22%')).toBeInTheDocument();
  const projects = screen.getByRole('region', { name: 'Projects' });
  expect(within(projects).getByRole('heading', { level: 2, name: 'Projects' })).toBeInTheDocument();
  expect(within(projects).getByText('2 from TeamOS')).toBeInTheDocument();
  expect(within(projects).getAllByRole('heading', { level: 3 }).map((h) => h.textContent)).toEqual(['Portal', 'Mobile App']);
  expect(within(projects).getByRole('link', { name: 'Open Portal in TeamOS' })).toHaveAttribute(
    'href',
    'https://www.notion.so/example-portal',
  );
  expect(within(projects).queryByRole('link', { name: /Mobile App/ })).not.toBeInTheDocument();
  expect(within(projects).getByText('Status: Active')).toBeInTheDocument();
  expect(within(projects).getByText('Status: Planned')).toBeInTheDocument();
  expect(within(projects).getByText('edited 2026-11-20')).toBeInTheDocument();
  expect(within(projects).getByText('Started 2026-03-01')).toBeInTheDocument();
  expect(within(projects).getAllByText(/^Started /)).toHaveLength(1);
  const teamos = screen.getByRole('region', { name: 'TeamOS projects' });
  expect(within(teamos).getByText('2 projects')).toBeInTheDocument();
  expect(within(teamos).getByText('Active').nextSibling).toHaveTextContent('1');
  expect(within(teamos).getByRole('link', { name: 'See all projects' })).toHaveAttribute('href', '#client-projects');
  expect(within(teamos).queryByText('Portal')).not.toBeInTheDocument();
  expect((await axe(container)).violations).toEqual([]);
}, 20000);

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
  expect(screen.getByRole('list', { name: 'Linked sources' })).toHaveTextContent('Jira: no linked record');
  expect(screen.queryByRole('region', { name: 'Projects' })).not.toBeInTheDocument();
  for (const title of [
    'Hours per person (MOCO)',
    'Open deals (HubSpot)',
    'Jira delivery health',
    'TeamOS projects',
  ]) {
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

it('[REQ-030] without an enabled Jira connector the page hides every Jira part and shows 3 stat cards', async () => {
  open(full, 200, on('moco', 'hubspot'));
  await screen.findByRole('heading', { level: 1, name: 'Acme Test GmbH' });
  await screen.findByRole('region', { name: 'Open deals (HubSpot)' });
  expect(screen.queryByText(/Jira/)).not.toBeInTheDocument();
  expect(screen.queryByText('Delivery health')).not.toBeInTheDocument();
  expect(screen.getAllByText(/^(Hours|Open deals|Linked records)$/)).toHaveLength(3);
  // The Jira link no longer counts while Jira is hidden: only MOCO and TeamOS links remain.
  expect(screen.getByText('Linked records').parentElement).toHaveTextContent('2');
});

it('[REQ-030] without an enabled HubSpot connector the page hides every Deals part', async () => {
  open(full, 200, on('jira'));
  await screen.findByRole('region', { name: 'Jira delivery health' });
  expect(screen.queryByText(/HubSpot/)).not.toBeInTheDocument();
  expect(screen.queryByText('Open deals')).not.toBeInTheDocument();
  expect(screen.getByText('3 of 3 sources linked')).toBeInTheDocument();
});

it('[REQ-030] without Jira and HubSpot the stat row has 2 cards and the counts leave both out', async () => {
  const links = [...full.links, { source: 'hubspot', sourceId: 'h-1', name: 'Acme HS' }];
  open({ ...full, links }, 200, on('moco'));
  await screen.findByRole('region', { name: 'TeamOS projects' });
  expect(screen.getAllByText(/^(Hours|Open deals|Delivery health|Linked records)$/)).toHaveLength(2);
  expect(screen.getByText('Linked records').parentElement).toHaveTextContent('2');
  expect(screen.getByText('2 of 2 sources linked')).toBeInTheDocument();
});

it('[REQ-030] several records per source: the badge counts them and the list shows every one', async () => {
  const links = [
    { source: 'moco', sourceId: 'm-1', name: 'Acme MOCO' },
    { source: 'moco', sourceId: 'm-2', name: null },
    { source: 'jira', sourceId: 'j-1', name: 'ACME' },
  ];
  open({ ...full, links });
  const records = await screen.findByRole('region', { name: 'Source records' });
  expect(within(records).getByText(/MOCO: Acme MOCO/)).toBeInTheDocument();
  expect(within(records).getByText(/MOCO: m-2/)).toBeInTheDocument();
  expect(within(records).getByText(/Jira: ACME/)).toBeInTheDocument();
  expect(screen.getByRole('list', { name: 'Linked sources' })).toHaveTextContent('MOCO: linked · 2 records');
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

it.each([
  ['overdue share 0.2 is healthy', project(0.2, null), 'Healthy'],
  ['overdue share just above 0.2 is at risk', project(0.21, null), 'At risk'],
  ['sprint completion 0.69 is at risk', project(0.1, 0.69), 'At risk'],
  ['sprint completion 0.7 is healthy', project(0.1, 0.7), 'Healthy'],
])('[REQ-030] delivery health: %s', async (_name, delivery, word) => {
  open({ ...full, ...delivery });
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
  await screen.findByRole('region', { name: 'TeamOS projects' });
  expect(screen.queryByText(/Jira|HubSpot|Open deals|Acme HS/)).not.toBeInTheDocument();
  expect(screen.getByText('Linked records').parentElement).toHaveTextContent('2');
});

it('[REQ-030] a 422 for the client id shows the not-found message', async () => {
  open({}, 422);
  expect(await within(await screen.findByRole('main')).findByRole('alert')).toHaveTextContent('This client does not exist.');
});

it('[REQ-030] a linked TeamOS client without projects shows the empty-state text', async () => {
  const { container } = open({ ...full, teamos: { status: 'ok', projects: [] } });
  const card = await screen.findByRole('region', { name: 'TeamOS projects' });
  expect(card).toHaveTextContent(
    'No TeamOS project names this client yet. A project shows here when the Client property of its row in the TeamOS projects database names this client.',
  );
  expect(within(card).queryByRole('list')).toBeNull();
  expect(screen.queryByRole('region', { name: 'Projects' })).not.toBeInTheDocument();
  expect((await axe(container)).violations).toEqual([]);
});

it('[REQ-030] the TeamOS card counts per status, sorted by count then name, and a null status is "No status"', async () => {
  const p = (id: string, status: string | null) => ({ projectId: id, name: id, status, url: null, lastEditedAt: null, startDate: null, links: {} });
  const projects = [p('a', 'Planned'), p('b', null), p('c', 'Active'), p('d', 'Planned')];
  open({ ...full, teamos: { status: 'ok', projects } });
  const card = await screen.findByRole('region', { name: 'TeamOS projects' });
  expect(within(card).getByText('4 projects')).toBeInTheDocument();
  expect(within(card).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
    'Planned2',
    'Active1',
    'No status1',
  ]);
});

it('[REQ-030] one project reads "1 project" and a project without status shows no badge', async () => {
  const solo = { projectId: 'a', name: 'Solo', status: null, url: null, lastEditedAt: null, startDate: null, links: {} };
  open({ ...full, teamos: { status: 'ok', projects: [solo] } });
  const projects = await screen.findByRole('region', { name: 'Projects' });
  expect(screen.getByText('1 project')).toBeInTheDocument();
  expect(within(projects).queryByText(/^Status:/)).not.toBeInTheDocument();
});

it('[REQ-030] a TeamOS project with a non-http URL shows the plain name, not a link', async () => {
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

it('[REQ-030] [REQ-076] a source record with a safe URL is a link; null and javascript: URLs stay text', async () => {
  const links = [
    { source: 'moco', sourceId: 'm-1', name: 'Acme MOCO', url: 'https://synthetic.mocoapp.com/projects/m-1' },
    { source: 'jira', sourceId: 'j-1', name: 'ACME', url: null },
    { source: 'hubspot', sourceId: 'h-1', name: 'Acme HS', url: 'javascript:alert(1)' },
  ];
  open({ ...full, links });
  const records = await screen.findByRole('region', { name: 'Source records' });
  expect(within(records).getByRole('link', { name: 'Open Acme MOCO in MOCO' })).toHaveAttribute(
    'href',
    'https://synthetic.mocoapp.com/projects/m-1',
  );
  expect(within(records).getAllByRole('link')).toHaveLength(1);
  expect(within(records).getByText(/Jira: ACME/)).toBeInTheDocument();
  expect(within(records).getByText(/HubSpot: Acme HS/)).toBeInTheDocument();
  expect(within(records).getByText('m-1')).toBeInTheDocument();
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

test('[REQ-030] [REQ-076] a nested list line keeps its two-space indent and wraps instead of collapsing', async () => {
  const nested = { projectId: 'p8', name: 'Portal', status: null, url: null, lastEditedAt: null, successCriteria: '- parent\n  - child' };
  open({ ...full, teamos: { status: 'ok', projects: [nested] } });
  const projects = await screen.findByRole('region', { name: 'Projects' });
  const text = within(projects).getByText('- parent', { exact: false, normalizer: (s) => s });
  expect(text.textContent).toBe('- parent\n  - child');
  expect(text).toHaveClass('whitespace-pre-wrap');
  expect(text).not.toHaveClass('whitespace-pre-line');
});

it.each([
  ['a raised overdue threshold makes 0.21 healthy', project(0.21, null), { overdueSharePercent: 25, sprintCompletionPercent: 70 }, 'Healthy'],
  ['a lowered overdue threshold makes 0.15 at risk', project(0.15, null), { overdueSharePercent: 10, sprintCompletionPercent: 70 }, 'At risk'],
  ['a lowered completion threshold makes 0.65 healthy', project(0.1, 0.65), { overdueSharePercent: 20, sprintCompletionPercent: 60 }, 'Healthy'],
  ['a raised completion threshold makes 0.75 at risk', project(0.1, 0.75), { overdueSharePercent: 20, sprintCompletionPercent: 80 }, 'At risk'],
])('[REQ-032] delivery health uses the thresholds of the API: %s', async (_name, delivery, thresholds, word) => {
  limits = thresholds;
  open({ ...full, ...delivery });
  const card = (await screen.findByText('Delivery health')).parentElement as HTMLElement;
  expect(within(card).getByText(word)).toBeInTheDocument();
});

it('[REQ-032] without thresholds from the API the delivery health shows no word', async () => {
  limits = null;
  open({ ...full, ...project(0.9, 0.1) });
  const card = (await screen.findByText('Delivery health')).parentElement as HTMLElement;
  expect(within(card).queryByText(/Healthy|At risk/)).not.toBeInTheDocument();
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
