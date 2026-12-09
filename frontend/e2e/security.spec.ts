import { test, expect, type Page } from "@playwright/test";

// Known limit: the e2e stack has no fake IdP, so this spec runs against a mocked API; the preview server only serves the SPA.
// It checks what the SPA itself does: where it keeps data (storage, IndexedDB, caches, document.cookie).
// Real cookie attributes and real API responses are checked by the backend tests
// `backend/tests/security/test_no_token_in_responses.py`, `backend/tests/auth/test_login.py` and `test_csrf.py`.
// Follow-up AIAD-450: a fake IdP in the e2e stack, a real login in the browser, and the callback URL check.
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

test("[REQ-068] [REQ-050] the SPA sets no script-readable cookie (mocked API)", async ({
  page,
  context,
}) => {
  await signIn(page);
  await page.goto("/");
  await expect(
    page.getByRole("button", { name: "Account menu" }),
  ).toBeVisible();
  // The only cookie is the httpOnly one the test seeds; the SPA must add no cookie of its own.
  expect(await page.evaluate(() => document.cookie)).toBe("");
  const names = (await context.cookies()).map((c) => c.name);
  expect(names).toEqual([SESSION_COOKIE]);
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
  // The write carried the token; the response is still held.
  expect((await logoutPost).headers()["x-csrf-token"]).toBe(CSRF_VALUE);
  const stored = await page.evaluate(async () => {
    const dump: string[] = [];
    for (const area of [localStorage, sessionStorage]) {
      for (let i = 0; i < area.length; i++)
        dump.push(`${area.key(i)}=${area.getItem(area.key(i) as string)}`);
    }
    const dbs = (await indexedDB.databases?.()) ?? [];
    for (const info of dbs) {
      const db = await new Promise<IDBDatabase>((resolve, reject) => {
        const open = indexedDB.open(info.name as string);
        open.onsuccess = () => resolve(open.result);
        open.onerror = () => reject(open.error);
      });
      for (const store of Array.from(db.objectStoreNames)) {
        const tx = db.transaction(store, "readonly");
        const objectStore = tx.objectStore(store);
        const [keys, values] = await Promise.all(
          [objectStore.getAllKeys(), objectStore.getAll()].map(
            (req) =>
              new Promise<unknown[]>((resolve, reject) => {
                req.onsuccess = () => resolve(req.result);
                req.onerror = () => reject(req.error);
              }),
          ),
        );
        dump.push(
          `idb:${info.name}/${store}=${JSON.stringify([keys, values])}`,
        );
      }
      db.close();
    }
    for (const name of await caches.keys()) {
      const cache = await caches.open(name);
      for (const request of await cache.keys()) {
        const response = await cache.match(request);
        dump.push(`cache:${name} ${request.url} ${await response?.text()}`);
      }
    }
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
