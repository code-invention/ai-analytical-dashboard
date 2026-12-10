import { test, expect, type Page } from "@playwright/test";
import { checkAxe } from "../support/screens";

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: "t1", name: "Northwind Demo", roles: ["admin"] };
const idle = { state: "none", runAfter: null, endedAt: null, counts: {} };
const card = (source: string, over: object) => ({
  source,
  enabled: true,
  hasCredentials: true,
  filters: {},
  paused: false,
  status: "connected",
  lastSuccessAt: "2026-12-08T18:42:00Z",
  lastRun: null,
  counts: {},
  firstImport: idle,
  ...over,
});
const overview = [
  card("moco", {
    firstImport: {
      state: "succeeded",
      runAfter: null,
      endedAt: "2026-12-08T18:42:00Z",
      counts: { time_entry: 1234, user: 56, absence: 78 },
    },
  }),
  card("teamos", { counts: { project: 12 } }),
  card("jira", {
    status: "sync_failed",
    lastRun: {
      status: "failed",
      message: "Jira did not answer. The import continues where it stopped.",
    },
    firstImport: { ...idle, state: "failed" },
  }),
  card("hubspot", { status: "not_connected", hasCredentials: false }),
];
// Anonymised from the AIAD-327 case.
const records = [
  {
    sourceId: "a1",
    name: "Example Client GmbH",
    group: "g1",
    selected: true,
    hint: null,
  },
  {
    sourceId: "a2",
    name: "Example-Client GmbH",
    group: "g1",
    selected: false,
    hint: { kind: "lookalike", name: "Example Client GmbH" },
  },
  {
    sourceId: "b1",
    name: "Sample AG",
    group: "g2",
    selected: true,
    hint: null,
  },
  {
    sourceId: "c1",
    name: "Demo KG",
    group: "g3",
    selected: false,
    hint: { kind: "existing_client", clientName: "Demo KG" },
  },
];

async function mockApi(page: Page, clients: unknown[] = []) {
  const me = {
    userId: "u1",
    name: "Ada Lovelace",
    email: "ada@example.test",
    roles: ["admin"],
    activeTenant: tenant,
    tenants: [tenant],
  };
  await page.route("**/api/me", (r) => r.fulfill({ json: me }));
  await page.route("**/api/freshness", (r) => r.fulfill({ json: [] }));
  await page.route("**/api/auth/csrf", (r) =>
    r.fulfill({ json: { token: "x" } }),
  );
  await page.route("**/api/admin/prebuilt-dashboards", (r) =>
    r.fulfill({ json: { state: "none" } }),
  );
  await page.route("**/api/admin/connectors", (r) =>
    r.fulfill({ json: overview }),
  );
  await page.route("**/api/admin/registry/clients/review**", (r) =>
    r.fulfill({ json: { records } }),
  );
  await page.route("**/api/admin/registry/clients/from-source", (r) =>
    r.fulfill({ json: { created: 2, unchanged: 1 } }),
  );
  await page.route("**/api/clients**", (r) => r.fulfill({ json: clients }));
}

const STATES = [
  [
    "cards",
    "/admin/data-sources",
    "Import finished on 8 Dec at 19:42: 1,234 time entries, 56 people, 78 absences.",
  ],
  [
    "review",
    "/admin/data-sources/teamos/review-clients",
    "Example-Client GmbH",
  ],
  ["clients-empty", "/clients", "No clients yet"],
] as const;

for (const [label, viewport, scale] of [
  ["1280", { width: 1280, height: 800 }, 1],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ["200pct", { width: 640, height: 400 }, 2],
] as const) {
  for (const [state, path, text] of STATES) {
    test(`[REQ-093] [REQ-076] ${state} at ${label}`, async ({
      browser,
      browserName,
    }) => {
      test.skip(browserName !== "chromium", "Chromium screenshots only");
      const context = await browser.newContext({
        viewport,
        deviceScaleFactor: scale,
      });
      const page = await context.newPage();
      await mockApi(page);
      await page.goto(path);
      await expect(page.getByText(text).first()).toBeVisible();
      await page.screenshot({
        path: `test-results/screens/aiad-376-${state}-${label}.png`,
      });
      await context.close();
    });
  }
}

test("[REQ-093] [REQ-076] the review page has no serious axe violation and works by keyboard", async ({
  page,
}) => {
  await mockApi(page);
  await page.goto("/admin/data-sources/teamos/review-clients");
  const first = page.getByRole("checkbox", {
    name: "Select Example Client GmbH",
  });
  await expect(first).toBeChecked();
  await expect(
    page.getByRole("checkbox", { name: "Select Example-Client GmbH" }),
  ).not.toBeChecked();
  await expect(page.getByText("Looks like the client Demo KG")).toBeVisible();
  await expect(
    page.getByText(
      "This name looks like Example Client GmbH. AIAD creates one client and suggests this record as a link.",
    ),
  ).toBeVisible();
  await checkAxe(page);
  await first.focus();
  await page.keyboard.press("Space");
  await expect(first).not.toBeChecked();
  await page.keyboard.press("Space");
  await page
    .getByRole("button", { name: "Create clients from TeamOS" })
    .focus();
  await page.keyboard.press("Enter");
  await expect(
    page
      .getByRole("group", { name: "Notifications" })
      .filter({ hasText: "AIAD created 2 clients. 1 record did not change." })
      .first(),
  ).toBeVisible();
});

test("[REQ-093] [REQ-076] the cards page with the result line has no serious axe violation", async ({
  page,
}) => {
  await mockApi(page);
  await page.goto("/admin/data-sources");
  await expect(
    page.getByRole("link", { name: "Review clients (4) from TeamOS" }),
  ).toBeVisible();
  await checkAxe(page);
});
