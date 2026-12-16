import { test, expect, type Page } from "@playwright/test";
import { checkAxe } from "../support/screens";

// Synthetic data only (ADR-008): the API is mocked.
const tenants = [{ id: "t1", name: "Northwind Demo", roles: ["management"] }];
const sentence =
  "The synthetic portal gives staff one place for requests and status. ";
const long = sentence.repeat(22).trim().slice(0, 1500);
const list = Array.from({ length: 30 }, (_, i) =>
  i === 0
    ? "- Criterion 1 is met\n  - Nested check of criterion 1\n  - Second nested check"
    : `- Criterion ${i + 1} is met`,
).join("\n");
const short = "Fewer manual steps for the demo team.";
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
        overview: long,
        successCriteria: list,
        businessValue: short,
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
        businessValue: long,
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
  test(`[REQ-030] [REQ-076] client 360 text sections at ${label}: shortened, one open`, async ({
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
      section.getByRole("button", { name: "Show more of Overview of Portal" }),
    ).toBeVisible();
    await page.screenshot({
      path: `test-results/screens/aiad-398-shortened-${label}.png`,
      fullPage: true,
    });
    await section
      .getByRole("button", { name: "Show more of Overview of Portal" })
      .click();
    await page.screenshot({
      path: `test-results/screens/aiad-398-open-${label}.png`,
      fullPage: true,
    });
    await context.close();
  });

  test(`[REQ-030] [REQ-076] a long section has Show more, a short one has none, no clamped text is hidden without a button at ${label}`, async ({
    browser,
  }) => {
    const context = await browser.newContext({ viewport });
    const page = await context.newPage();
    await mockApi(page);
    await page.goto("/clients/c1");
    const section = page.getByRole("region", { name: "Projects", exact: true });
    await expect(
      section.getByRole("button", { name: /^Show more of/ }),
    ).toHaveCount(3);
    await expect(
      section.getByRole("button", { name: /Business value of Portal/ }),
    ).toHaveCount(0);
    const rows = await page.evaluate(() =>
      [...document.querySelectorAll<HTMLElement>("[data-clamped]")].map(
        (el) => ({
          overflow: el.scrollHeight > el.clientHeight,
          button: el.nextElementSibling?.tagName === "BUTTON",
        }),
      ),
    );
    expect(rows.length).toBe(4);
    for (const r of rows) expect(r.button).toBe(r.overflow);
    await context.close();
  });
}

test("[REQ-030] [REQ-076] a keyboard-only walk reaches every Show more button; Enter and Space toggle, focus stays", async ({
  page,
  browserName,
}) => {
  await mockApi(page);
  await page.goto("/clients/c1");
  const section = page.getByRole("region", { name: "Projects", exact: true });
  const names = [
    "of Overview of Portal",
    "of Success criteria of Portal",
    "of Business value of Mobile App",
  ];
  await expect(section.getByRole("button", { name: /^Show more/ })).toHaveCount(
    3,
  );
  await page.locator("body").click({ position: { x: 1, y: 1 } });
  for (const [i, name] of names.entries()) {
    const button = section.getByRole("button", { name: new RegExp(name) });
    let guard = 0;
    while (!(await button.evaluate((el) => el === document.activeElement))) {
      await page.keyboard.press("Tab");
      expect(++guard).toBeLessThan(60);
    }
    await expect(button).toHaveAttribute("aria-expanded", "false");
    await page.keyboard.press(i === 1 ? "Space" : "Enter");
    const open = section.getByRole("button", { name: `Show less ${name}` });
    await expect(open).toBeFocused();
    await expect(open).toHaveAttribute("aria-expanded", "true");
    await page.keyboard.press("Enter");
    await expect(
      section.getByRole("button", { name: `Show more ${name}` }),
    ).toBeFocused();
  }
  if (browserName !== "firefox") await checkAxe(page);
});

test("[REQ-030] [REQ-076] a nested list line shows its indent at 1280 px and reflows at 200% zoom with no horizontal scroll", async ({
  browser,
  browserName,
}) => {
  test.skip(browserName !== "chromium", "Chromium screenshots only");
  for (const [label, viewport, scale] of [
    ["1280x800", { width: 1280, height: 800 }, 1],
    // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
    ["200pct", { width: 640, height: 400 }, 2],
  ] as const) {
    const context = await browser.newContext({
      viewport,
      deviceScaleFactor: scale,
    });
    const page = await context.newPage();
    await mockApi(page);
    await page.goto("/clients/c1");
    const section = page.getByRole("region", { name: "Projects", exact: true });
    // A line with a dash is a list item; a nested line starts further right than its parent.
    const item = (text: string) =>
      section.getByRole("listitem").filter({ hasText: text }).locator("span").last();
    const parent = item("Criterion 1 is met");
    const child = item("Nested check");
    await expect(child).toBeVisible();
    expect((await child.boundingBox())!.x).toBeGreaterThan(
      (await parent.boundingBox())!.x,
    );
    const block = await child.evaluate((el) => {
      const box = el.closest<HTMLElement>("[data-clamped]")!;
      return {
        wrap: getComputedStyle(el).whiteSpace,
        // ADR-015: the page keeps a 1280 px minimum; the text itself must not scroll.
        scrolls: box.scrollWidth > box.clientWidth,
      };
    });
    expect(block).toEqual({ wrap: "pre-wrap", scrolls: false });
    await section.screenshot({
      path: `test-results/screens/aiad-425-nested-${label}.png`,
    });
    await context.close();
  }
});
