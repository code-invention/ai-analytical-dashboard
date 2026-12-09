import { test, expect, type Page } from "@playwright/test";

// Known limit: the repository has no fake IdP, so this spec runs against a mocked API; the preview server only serves the SPA.
// It checks what the SPA itself does: where it keeps data (storage, IndexedDB, caches, URL, document.cookie).
// The real cookie attributes and API responses are covered by the backend tests
// `backend/tests/auth/test_login.py` (session cookie: httpOnly, Secure, SameSite) and `backend/tests/auth/test_csrf.py`.
// The real session cookie name has a __Host- prefix, which a browser accepts only over https; the test serves http.
const SESSION_COOKIE = "aiad_session";
const tenant = { id: "t1", name: "Tenant One", roles: ["management"] };
const me = {
  userId: "u1",
  activeTenant: tenant,
  roles: ["management"],
  tenants: [tenant],
};
const baseUrl = process.env.E2E_BASE_URL ?? "http://localhost:4173";
// Built from parts so the literal does not look like a real credential to a secret scanner.
const CSRF_VALUE = ["csrf", "value", "for", "test"].join("-");
const JWT = /eyJ[\w-]+\.[\w-]+\.[\w-]+/;
const TOKEN_KEY = /(access|refresh|id)[_-]?token/i;

async function signIn(page: Page) {
  await page.context().addCookies([
    {
      name: SESSION_COOKIE,
      value: "opaque-session-id",
      url: baseUrl,
      httpOnly: true,
      sameSite: "Lax",
    },
  ]);
  await page.route("**/api/me", (route) => route.fulfill({ json: me }));
  await page.route("**/api/auth/csrf", (route) =>
    route.fulfill({ json: { token: CSRF_VALUE } }),
  );
  await page.route(/\/api\/(freshness|dashboards|chat\/sessions)/, (route) =>
    route.fulfill({ json: [] }),
  );
  await page.route("**/health", (route) =>
    route.fulfill({ status: 200, body: "ok" }),
  );
}

test("[REQ-068] [REQ-050] after login the SPA cannot read any cookie through document.cookie (mocked API)", async ({
  page,
  context,
}) => {
  await signIn(page);
  await page.goto("/");
  await expect(
    page.getByRole("button", { name: "Account menu" }),
  ).toBeVisible();
  const cookies = await context.cookies();
  expect(cookies.length).toBeGreaterThan(0);
  expect(cookies.every((c) => c.httpOnly)).toBe(true);
  expect(await page.evaluate(() => document.cookie)).toBe("");
});

test("[REQ-068] [REQ-050] after login and a write, no token (CSRF included) is in storage, IndexedDB, caches, cookies or URL", async ({
  page,
  context,
}) => {
  await signIn(page);
  // Hold the logout response, so the page cannot navigate away before the storage dump is done.
  let release: () => void = () => {};
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/api/auth/logout", async (route) => {
    await held;
    await route.fulfill({ status: 204 });
  });
  await page.goto("/");
  await expect(
    page.getByRole("button", { name: "Account menu" }),
  ).toBeVisible();
  // The SPA fetches the CSRF token only on a write; "Sign out" is a POST.
  const csrfFetch = page.waitForRequest("**/api/auth/csrf");
  const logoutPost = page.waitForRequest("**/api/auth/logout");
  await page.getByRole("button", { name: "Account menu" }).click();
  await page.getByRole("menuitem", { name: "Sign out" }).click();
  await csrfFetch;
  await logoutPost; // the write was sent with the token; the response is still held
  const stored = await page.evaluate(async () => {
    const dump: string[] = [];
    for (const area of [localStorage, sessionStorage]) {
      for (let i = 0; i < area.length; i++)
        dump.push(`${area.key(i)}=${area.getItem(area.key(i) as string)}`);
    }
    const dbs = (await indexedDB.databases?.()) ?? [];
    dump.push(...dbs.map((d) => `idb:${d.name}`));
    dump.push(...(await caches.keys()));
    return dump.join(String.fromCharCode(10));
  });
  const cookieDump = JSON.stringify(await context.cookies());
  const html = await page.content();
  const url = page.url();
  release();
  expect(stored).not.toMatch(JWT);
  expect(stored).not.toMatch(TOKEN_KEY);
  expect(stored).not.toContain(CSRF_VALUE); // the CSRF token stays in memory
  expect(cookieDump).not.toMatch(JWT);
  expect(cookieDump).not.toMatch(TOKEN_KEY);
  expect(cookieDump).not.toContain(CSRF_VALUE);
  expect(html).not.toMatch(JWT);
  expect(html).not.toContain(CSRF_VALUE);
  expect(url).not.toContain(CSRF_VALUE);
});

test("[REQ-068] the page URL never carries a token after login", async ({
  page,
}) => {
  await signIn(page);
  await page.goto("/?view=week");
  await expect(
    page.getByRole("button", { name: "Account menu" }),
  ).toBeVisible();
  expect(page.url()).not.toMatch(JWT);
  expect(page.url()).not.toMatch(TOKEN_KEY);
});
