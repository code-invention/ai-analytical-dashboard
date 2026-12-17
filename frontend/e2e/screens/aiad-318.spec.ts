import { test, expect, type Page } from '@playwright/test';
import { checkAxe, saveScreens } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenants = [{ id: 't1', name: 'Northwind Demo', roles: ['management'] }];
const none = { status: 'no_linked_record' };

const full = {
  clientId: 'c1',
  name: 'Fabrikam Demo GmbH',
  links: [
    { source: 'moco', sourceId: 'm-1', name: 'Fabrikam' },
    { source: 'jira', sourceId: 'j-1', name: 'FAB' },
    { source: 'teamos', sourceId: 't-1', name: null },
    { source: 'hubspot', sourceId: 'h-1', name: 'Fabrikam' },
  ],
  hours: {
    status: 'ok',
    total: 412.5,
    persons: [
      { personId: 'p1', name: 'Ada Example', hours: 142 },
      { personId: 'p2', name: 'Grace Sample', hours: 118.5 },
      { personId: 'p3', name: 'Linus Demo', hours: 96 },
      { personId: 'p4', name: 'Edsger Test', hours: 56 },
    ],
  },
  deals: {
    status: 'ok',
    deals: [
      {
        id: 'd1',
        name: 'Platform renewal',
        stage: 'Proposal',
        amount: 48000,
        currency: 'EUR',
        closeDate: '2026-12-31',
      },
      {
        id: 'd2',
        name: 'Data audit',
        stage: 'Negotiation',
        amount: 12500,
        currency: 'EUR',
        closeDate: '2027-01-20',
      },
    ],
  },
  delivery: {
    status: 'ok',
    projects: [
      {
        projectId: 'j1',
        name: 'Customer portal',
        openIssues: 24,
        overdueIssues: 3,
        overdueShare: 0.12,
        sprintCompletion: 0.8,
        openBugs: 5,
      },
      {
        projectId: 'j2',
        name: 'Reporting',
        openIssues: 9,
        overdueIssues: 1,
        overdueShare: 0.11,
        sprintCompletion: null,
        openBugs: 2,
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
      },
      {
        projectId: 'p2',
        name: 'Mobile App',
        status: 'Planned',
        url: 'https://www.notion.so/example-mobile',
        lastEditedAt: '2026-10-02T10:00:00Z',
      },
    ],
  },
};

const partial = {
  ...full,
  name: 'Contoso Demo AG',
  links: full.links.slice(0, 2),
  deals: none,
  teamos: none,
};

// axe crashes the Firefox page in these specs (same as AIAD-319); Chromium covers them.
test.skip(({ browserName }) => browserName === 'firefox', 'axe crashes the Firefox page');

async function mockApi(page: Page, body: unknown, connectors = ['jira', 'hubspot']) {
  await page.route('**/api/me', (route) =>
    route.fulfill({
      json: {
        userId: 'u1',
        name: 'Ada Lovelace',
        activeTenant: tenants[0],
        roles: ['management'],
        tenants,
      },
    }),
  );
  await page.route('**/api/freshness', (route) =>
    route.fulfill({
      json: [
        {
          source: 'moco',
          lastSuccessAt: '2026-12-04T08:15:00Z',
          status: 'ok',
          message: 'Data is current.',
        },
        ...connectors.map((source) => ({
          source,
          lastSuccessAt: '2026-12-04T08:10:00Z',
          status: 'ok',
          message: 'Data is current.',
        })),
      ],
    }),
  );
  await page.route('**/api/clients/c1/360', (route) => route.fulfill({ json: body }));
}

test('[REQ-030] [REQ-076] a fully linked client shows the header with the key figures and every section', async ({ page }) => {
  await mockApi(page, full);
  await page.goto('/clients/c1');
  await expect(page.getByRole('heading', { level: 1, name: 'Fabrikam Demo GmbH' })).toBeVisible();
  const badges = page.getByRole('list', { name: 'Linked sources' }).getByRole('listitem');
  await expect(badges).toHaveCount(3);
  await expect(page.getByText('no linked record')).toHaveCount(0);
  const figures = page.getByRole('group', { name: 'Key figures' });
  for (const label of ['Projects', 'Open deals', 'Delivery health'])
    await expect(figures.getByRole('term').filter({ hasText: label })).toHaveCount(1);
  // The page has no MOCO part and no list of source records (Tech Lead, 2026-12-15).
  await expect(page.getByRole('main').getByText(/MOCO|Hours|Source records|Linked records/)).toHaveCount(0);
  await expect(page.getByRole('img', { name: /Bar chart/ })).toHaveCount(0);
  await expect(page.getByRole('region', { name: 'Jira delivery health' })).toBeVisible();
  await checkAxe(page);
  await saveScreens(page, 'aiad-318-full');
});

test('[REQ-030] [REQ-076] a client with two unlinked sources shows compact empty states', async ({ page }) => {
  await mockApi(page, partial);
  await page.goto('/clients/c1');
  await expect(page.getByRole('region', { name: 'Open deals (HubSpot)' }).getByText('No linked record')).toBeVisible();
  await expect(page.getByRole('region', { name: 'Projects', exact: true }).getByText('No linked record')).toBeVisible();
  await checkAxe(page);
  await saveScreens(page, 'aiad-318-partial');
});

test('[REQ-030] [REQ-076] without a Jira connector the Jira parts are hidden', async ({ page }) => {
  await mockApi(page, partial, ['hubspot']);
  await page.goto('/clients/c1');
  await expect(page.getByRole('heading', { level: 1, name: 'Contoso Demo AG' })).toBeVisible();
  await expect(page.getByRole('region', { name: 'Open deals (HubSpot)' })).toBeVisible();
  await expect(page.getByText(/Jira/)).toHaveCount(0);
  const figures = page.getByRole('group', { name: 'Key figures' });
  await expect(figures.getByRole('term').filter({ hasText: 'Open deals' })).toHaveCount(1);
  await expect(figures.getByRole('term').filter({ hasText: 'Delivery health' })).toHaveCount(0);
  await checkAxe(page);
  await saveScreens(page, 'aiad-318-no-jira');
});

test('[REQ-030] [REQ-076] without Jira and HubSpot connectors both parts are hidden and only the Notion figures remain', async ({
  page,
}) => {
  await mockApi(page, partial, []);
  await page.goto('/clients/c1');
  await expect(page.getByRole('heading', { level: 1, name: 'Contoso Demo AG' })).toBeVisible();
  await expect(page.getByRole('region', { name: 'Projects', exact: true })).toBeVisible();
  await expect(page.getByText(/Jira|HubSpot/)).toHaveCount(0);
  await expect(page.getByRole('group', { name: 'Key figures' }).getByRole('term')).toHaveText(['Projects']);
  await checkAxe(page);
  await saveScreens(page, 'aiad-318-no-jira-no-hubspot');
});
