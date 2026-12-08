import { test, expect, type Page } from "@playwright/test";
import { checkAxe } from "../support/screens";

// Synthetic data only (ADR-008): the API is mocked.
const tenants = [{ id: "t1", name: "Northwind Demo", roles: ["management"] }];
const team = [
  { role: "Lead", name: "Alex Example", responsibilities: "Delivery and planning" },
  { role: "Developer", name: "Sam Sample", responsibilities: "Backend and data" },
  { role: "Client sponsor", name: "Pat Example", responsibilities: "Approvals" },
  { role: "Designer", name: "Robin Example", responsibilities: null },
];
const body = {
  clientId: "c1",
  name: "Fabrikam Demo GmbH",
  links: [
    { source: "moco", sourceId: "m-1", name: "Fabrikam", url: null },
    { source: "teamos", sourceId: "t-1", name: null, url: null },
  ],
  hours: {
    status: "ok",
    total: 412.5,
    persons: [
      { personId: "p1", name: "Ada Example", hours: 142 },
      { personId: "p2", name: "Grace Sample", hours: 118.5 },
    ],
  },
  deals: { status: "no_linked_record" },
  delivery: { status: "no_linked_record" },
  teamos: {
    status: "ok",
    projects: [
      {
        projectId: "p1",
        name: "Portal",
        status: "Active",
        url: "https://www.notion.so/example-portal",
        lastEditedAt: "2026-11-20T10:00:00Z",
        startDate: "2026-03-01",
        links: { prd: "https://example.com/prd" },
        overview: "A synthetic portal for requests and status.",
        successCriteria: "- Fewer manual steps\n- One place for status",
        businessValue: "Fewer manual steps for the demo team.",
        team,
      },
      {
        projectId: "p2",
        name: "Mobile App",
        status: "Planned",
        url: null,
        lastEditedAt: "2026-10-02T10:00:00Z",
        startDate: null,
        links: {},
        overview: null,
        successCriteria: null,
        businessValue: null,
        team: null,
      },
    ],
  },
};

async function mockApi(page: Page) {
  const me = {
    userId: "u1",
    name: "Ada Lovelace",
    activeTenant: tenants[0],
    roles: ["management"],
    tenants,
  };
  await page.route("**/api/me", (r) => r.fulfill({ json: me }));
  await page.route("**/api/freshness", (r) => r.fulfill({ json: [] }));
  await page.route("**/api/clients/c1/360", (r) => r.fulfill({ json: body }));
}

for (const [label, viewport] of [
  ["1280x800", { width: 1280, height: 800 }],
  ["1536x900", { width: 1536, height: 900 }],
] as const) {
  test(`[REQ-030] [REQ-076] client 360 team table at ${label}`, async ({
    browser,
    browserName,
  }) => {
    test.skip(browserName !== "chromium", "Chromium screenshots only");
    const context = await browser.newContext({ viewport });
    const page = await context.newPage();
    await mockApi(page);
    await page.goto("/clients/c1");
    const section = page.getByRole("region", { name: "Projects", exact: true });
    const table = section.getByRole("table", { name: "Team of Portal" });
    await expect(table.getByRole("columnheader")).toHaveText([
      "Role",
      "Name",
      "Responsibilities",
    ]);
    await expect(table.getByRole("row")).toHaveCount(5);
    await expect(section.getByRole("table")).toHaveCount(1);
    await expect(page.getByText("@", { exact: false })).toHaveCount(0);
    const noScroll = await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    );
    expect(noScroll).toBe(true);
    await page.screenshot({
      path: `test-results/screens/aiad-399-team-${label}.png`,
      fullPage: true,
    });
    await context.close();
  });
}

test("[REQ-030] [REQ-076] a very wide cell scrolls inside the table region, not the page", async ({
  browser,
}) => {
  const context = await browser.newContext({
    viewport: { width: 1280, height: 800 },
  });
  const page = await context.newPage();
  await mockApi(page);
  const wide = "W".repeat(200);
  body.teamos.projects[0].team = [
    { ...team[0], responsibilities: wide },
    ...team.slice(1),
  ];
  await page.goto("/clients/c1");
  const region = page.getByRole("region", { name: "Team of Portal" });
  await expect(region).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  expect(
    await region.evaluate((el) => el.scrollWidth > el.clientWidth),
  ).toBe(true);
  body.teamos.projects[0].team = team;
  await context.close();
});

test("[REQ-030] [REQ-076] a keyboard-only walk reaches the team table region; axe finds nothing", async ({
  page,
  browserName,
}) => {
  await mockApi(page);
  await page.goto("/clients/c1");
  const region = page
    .getByRole("region", { name: "Projects", exact: true })
    .getByRole("region", { name: "Team of Portal" });
  await page.locator("body").click({ position: { x: 1, y: 1 } });
  let guard = 0;
  while (!(await region.evaluate((el) => el === document.activeElement))) {
    await page.keyboard.press("Tab");
    expect(++guard).toBeLessThan(60);
  }
  await expect(region).toBeFocused();
  if (browserName !== "firefox") await checkAxe(page);
});
