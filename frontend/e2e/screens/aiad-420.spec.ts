import { test, expect } from "@playwright/test";
import { checkAxe } from "../support/screens";

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: "t1", name: "Northwind Demo", roles: ["admin"] };
const me = {
  userId: "u1",
  name: "Ada Lovelace",
  email: "ada@example.test",
  roles: ["admin"],
  activeTenant: tenant,
  tenants: [tenant],
};
const unlinked = [
  { source: "hubspot", sourceId: "h2", name: "Adventure Demo Ltd" },
  { source: "notion", sourceId: "n1", name: "Tailspin Demo" },
];

for (const [label, viewport] of [
  ["1280", { width: 1280, height: 800 }],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ["200pct", { width: 640, height: 400 }],
] as const) {
  test(`[REQ-017] [REQ-076] a failed Create client shows "Name taken" next to the table and keeps the focus at ${label}`, async ({
    browser,
    browserName,
  }) => {
    const context = await browser.newContext({
      viewport,
      deviceScaleFactor: label === "200pct" ? 2 : 1,
    });
    const page = await context.newPage();
    await page.route("**/api/me", (r) => r.fulfill({ json: me }));
    await page.route("**/api/freshness", (r) => r.fulfill({ json: [] }));
    await page.route("**/api/auth/csrf", (r) =>
      r.fulfill({ json: { token: "x" } }),
    );
    await page.route("**/api/admin/link-suggestions", (r) =>
      r.fulfill({ json: [] }),
    );
    await page.route("**/api/admin/registry/clients/unlinked-records", (r) =>
      r.fulfill({ json: unlinked }),
    );
    await page.route("**/api/admin/registry/clients", (r) =>
      r.request().method() === "POST"
        ? r.fulfill({ status: 409, json: { title: "Name taken" } })
        : r.fulfill({
            json: [{ id: "c1", name: "Fabrikam Demo GmbH", links: [] }],
          }),
    );
    await page.goto("/admin/mapping/clients");
    const button = page.getByRole("button", {
      name: "Create client from Adventure Demo Ltd",
    });
    await button.focus();
    await page.keyboard.press("Enter");
    const section = page
      .getByRole("heading", { level: 2, name: "Unlinked source records" })
      .locator("xpath=ancestor::section");
    await expect(section.getByRole("alert")).toContainText(
      "A client has this name already.",
    );
    await expect(button).toBeFocused();
    await expect(section.getByRole("alert")).toBeInViewport();
    if (browserName === "chromium") await checkAxe(page);
    await section.screenshot({
      path: `../docs/design/screens/aiad-420/inline-error-${label}.png`,
    });
    await context.close();
  });
}
