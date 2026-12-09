import { test, expect, type Page } from "@playwright/test";

// The API is mocked (fake IdP: the sign-in already happened); the preview server only serves the SPA.
// The only cookie the browser holds is the httpOnly session cookie, as the backend sets it.
// The real name has a __Host- prefix, which a browser accepts only over https; the test serves http.
const SESSION_COOKIE = "aiad_session";
const tenant = { id: "t1", name: "Tenant One", roles: ["management"] };
const me = {
  userId: "u1",
  activeTenant: tenant,
  roles: ["management"],
  tenants: [tenant],
};
const baseUrl = process.env.E2E_BASE_URL ?? "http://localhost:4173";
const JWT = /eyJ[\w-]+\.[\w-]+\.[\w-]+/;
const TOKEN_KEY = /(access|refresh|id)[_-]?token/i;

async function signIn(page: Page, bodies: string[]) {
  await page
    .context()
    .addCookies([
      {
        name: SESSION_COOKIE,
        value: "opaque-session-id",
        url: baseUrl,
        httpOnly: true,
        sameSite: "Lax",
      },
    ]);
  page.on("response", async (r) => {
    if (!new URL(r.url()).pathname.startsWith("/api/")) return;
    // The page can close while a body loads; that response is then not inspected.
    const text = await r.text().catch(() => "");
    const headers = await r.allHeaders().catch(() => ({}));
    bodies.push(text + JSON.stringify(headers));
  });
  await page.route("**/api/me", (route) => route.fulfill({ json: me }));
  await page.route("**/api/auth/csrf", (route) =>
    route.fulfill({ json: { token: "nonce.mac" } }),
  );
  await page.route(/\/api\/(freshness|dashboards|chat\/sessions)/, (route) =>
    route.fulfill({ json: [] }),
  );
  await page.route("**/health", (route) =>
    route.fulfill({ status: 200, body: "ok" }),
  );
}

test("[REQ-068] [REQ-050] after login only the httpOnly session cookie exists and JS cannot read it", async ({
  page,
  context,
}) => {
  await signIn(page, []);
  await page.goto("/");
  await expect(
    page.getByRole("button", { name: "Account menu" }),
  ).toBeVisible();
  const cookies = await context.cookies();
  expect(cookies.map((c) => c.name)).toEqual([SESSION_COOKIE]);
  expect(cookies.every((c) => c.httpOnly)).toBe(true);
  expect(await page.evaluate(() => document.cookie)).toBe("");
});

test("[REQ-068] [REQ-050] after login no token is in storage, cookies or API responses", async ({
  page,
  context,
}) => {
  const bodies: string[] = [];
  await signIn(page, bodies);
  await page.goto("/");
  await expect(
    page.getByRole("button", { name: "Account menu" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Account menu" }).click(); // loads the CSRF token on demand
  const stored = await page.evaluate(async () => {
    const dump: string[] = [];
    for (const area of [localStorage, sessionStorage]) {
      for (let i = 0; i < area.length; i++)
        dump.push(`${area.key(i)}=${area.getItem(area.key(i) as string)}`);
    }
    const dbs = (await indexedDB.databases?.()) ?? [];
    dump.push(...dbs.map((d) => `idb:${d.name}`));
    dump.push(...(await caches.keys()));
    return dump.join("\n");
  });
  expect(stored).not.toMatch(JWT);
  expect(stored).not.toMatch(TOKEN_KEY);
  expect(stored).not.toContain("nonce.mac"); // the CSRF token stays in memory
  const cookieDump = JSON.stringify(await context.cookies());
  expect(cookieDump).not.toMatch(JWT);
  expect(cookieDump).not.toMatch(TOKEN_KEY);
  expect(bodies.length).toBeGreaterThan(0);
  for (const body of bodies) {
    expect(body).not.toMatch(JWT);
    expect(body).not.toMatch(TOKEN_KEY);
  }
  const html = await page.content();
  expect(html).not.toMatch(JWT);
});

test("[REQ-068] the page URL never carries a token after login", async ({
  page,
}) => {
  await signIn(page, []);
  await page.goto("/?view=week");
  await expect(
    page.getByRole("button", { name: "Account menu" }),
  ).toBeVisible();
  expect(page.url()).not.toMatch(JWT);
  expect(page.url()).not.toMatch(TOKEN_KEY);
});
