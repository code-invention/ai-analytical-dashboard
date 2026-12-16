import { test, expect, type Page } from "@playwright/test";
import { checkAxe } from "../support/screens";

// Synthetic data only (ADR-008): the API is mocked.
const tenants = [{ id: "t1", name: "Northwind Demo", roles: ["management"] }];
const project = (
  id: string,
  name: string,
  status: string | null,
  url: string | null,
  edited: string | null,
) => ({
  projectId: id,
  name,
  status,
  url,
  lastEditedAt: edited,
});
const base = {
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
      { personId: "p3", name: "Linus Demo", hours: 96 },
    ],
  },
  deals: { status: "no_linked_record" },
  delivery: { status: "no_linked_record" },
  teamos: {
    status: "ok",
    projects: [
      project(
        "p1",
        "Portal",
        "Active",
        "https://www.notion.so/example-portal",
        "2026-11-20T10:00:00Z",
      ),
      project(
        "p2",
        "Mobile App",
        "Planned",
        "https://www.notion.so/example-mobile",
        "2026-10-02T10:00:00Z",
      ),
    ],
  },
};

const STATES = [
  ["projects", base, "Projects"],
  [
    "no-project",
    { ...base, teamos: { status: "ok", projects: [] } },
    "Projects",
  ],
  [
    "unlinked",
    {
      ...base,
      links: base.links.slice(0, 1),
      teamos: { status: "no_linked_record" },
    },
    "Projects",
  ],
] as const;

async function mockApi(page: Page, body: unknown) {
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

for (const [label, viewport, scale] of [
  ["1280", { width: 1280, height: 800 }, 1],
  ["1536", { width: 1536, height: 900 }, 1],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ["200pct", { width: 640, height: 400 }, 2],
] as const) {
  for (const [state, body, region] of STATES) {
    test(`[REQ-030] [REQ-076] client 360 ${state} at ${label}`, async ({
      browser,
      browserName,
    }) => {
      test.skip(browserName !== "chromium", "Chromium screenshots only");
      const context = await browser.newContext({
        viewport,
        deviceScaleFactor: scale,
      });
      const page = await context.newPage();
      await mockApi(page, body);
      await page.goto("/clients/c1");
      const target = page.getByRole("region", { name: region, exact: true });
      await expect(target).toBeVisible();
      // The full page at 1280 and 1536 px; at 200% zoom the viewport shows the part under test.
      if (label === "200pct") await target.scrollIntoViewIfNeeded();
      await page.screenshot({
        path: `test-results/screens/aiad-408-${state}-${label}.png`,
        fullPage: label !== "200pct",
      });
      await context.close();
    });
  }
}

test("[REQ-030] [REQ-076] the Projects section follows the client header, and the other states show no project card", async ({
  page,
  browserName,
}) => {
  await mockApi(page, base);
  await page.goto("/clients/c1");
  const section = page.getByRole("region", { name: "Projects", exact: true });
  await expect(section.getByRole("heading", { level: 3 })).toHaveCount(2);
  const header = await page
    .getByRole("group", { name: "Key figures" })
    .boundingBox();
  const box = await section.boundingBox();
  expect(box!.y).toBeGreaterThan(header!.y + header!.height);
  if (browserName !== "firefox") await checkAxe(page);
  for (const [, body] of STATES.slice(1)) {
    await page.unroute("**/api/clients/c1/360");
    await mockApi(page, body);
    await page.goto("/clients/c1");
    const empty = page.getByRole("region", { name: "Projects", exact: true });
    await expect(empty).toBeVisible();
    // The only heading that the empty state may add is "No linked record": no project card shows.
    await expect(
      empty.getByRole("heading", { level: 3 }).filter({ hasNotText: "No linked record" }),
    ).toHaveCount(0);
  }
});
