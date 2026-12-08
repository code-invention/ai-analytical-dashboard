import { test, expect, type Page } from "@playwright/test";
import { checkAxe } from "../support/screens";

// Synthetic data only (ADR-008): the API is mocked.
const tenants = [{ id: "t1", name: "Northwind Demo", roles: ["management"] }];
const allLinks = {
  prd: "https://example.com/prd",
  figma: "https://www.figma.com/file/example",
  githubBackend: "https://github.com/example-org/backend",
  githubFrontend: "https://github.com/example-org/frontend",
  board: "https://example.com/board",
  sharedFolder: "https://example.sharepoint.com/sites/portal",
  teamsChannel: "https://teams.example.com/channel",
};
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
        links: allLinks,
      },
      {
        projectId: "p2",
        name: "Mobile App",
        status: "Planned",
        url: null,
        lastEditedAt: "2026-10-02T10:00:00Z",
        startDate: null,
        links: {},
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
  test(`[REQ-030] [REQ-076] client 360 project links at ${label}`, async ({
    browser,
    browserName,
  }) => {
    test.skip(browserName !== "chromium", "Chromium screenshots only");
    const context = await browser.newContext({ viewport });
    const page = await context.newPage();
    await mockApi(page);
    await page.goto("/clients/c1");
    const section = page.getByRole("region", { name: "Projects", exact: true });
    await expect(
      section.getByRole("link", { name: "Open PRD of Portal (new tab)" }),
    ).toBeVisible();
    await page.screenshot({
      path: `test-results/screens/aiad-397-${label}.png`,
      fullPage: true,
    });
    await context.close();
  });
}

test("[REQ-030] [REQ-076] the links show for the project that has them, in order, and a keyboard walk reaches each", async ({
  page,
  browserName,
}) => {
  await mockApi(page);
  await page.goto("/clients/c1");
  const section = page.getByRole("region", { name: "Projects", exact: true });
  await expect(section.getByText("Started 2026-03-01")).toBeVisible();
  const list = section.getByRole("list", { name: "Links of Portal" });
  await expect(list.getByRole("link")).toHaveText([
    "PRD",
    "Figma",
    "GitHub backend",
    "GitHub frontend",
    "Board",
    "Shared folder",
    "Teams channel",
  ]);
  await expect(
    section.getByRole("list", { name: "Links of Mobile App" }),
  ).toHaveCount(0);
  await list.getByRole("link").first().focus();
  await expect(list.getByRole("link").first()).toBeFocused();
  // Tab walks every remaining link in order.
  for (const name of [
    "Figma",
    "GitHub backend",
    "GitHub frontend",
    "Board",
    "Shared folder",
    "Teams channel",
  ]) {
    await page.keyboard.press("Tab");
    await expect(
      list.getByRole("link", { name: `Open ${name} of Portal (new tab)` }),
    ).toBeFocused();
  }
  if (browserName !== "firefox") await checkAxe(page);
});
