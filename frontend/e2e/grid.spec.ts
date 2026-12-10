import { test, expect, type Locator, type Page } from '@playwright/test';

const tenants = [{ id: 't1', name: 'Tenant One', roles: ['management'] }];
const widget = (id: string, title: string, x: number) => ({
  id,
  x,
  y: 0,
  createdBy: 'u1',
  spec: {
    spec_version: 1,
    type: 'kpi',
    title,
    query: {},
    layout: { w: 4, h: 3 },
  },
});
const widgets = [widget('w1', 'Hours billed', 0), widget('w2', 'Open projects', 4)];

// Serves a dashboard and records the body of every layout save.
async function mockDashboard(page: Page, editable: boolean) {
  const saves: Record<string, number | string>[][] = [];
  await page.route('**/api/me', (route) =>
    route.fulfill({
      json: {
        userId: 'u1',
        activeTenant: tenants[0],
        roles: ['management'],
        tenants,
      },
    }),
  );
  await page.route('**/api/auth/csrf', (route) => route.fulfill({ json: { token: 'test-token' } }));
  await page.route('**/api/dashboards/d1', (route) =>
    route.fulfill({
      json: { id: 'd1', title: 'Delivery', kind: 'own', editable, widgets },
    }),
  );
  await page.route('**/api/query', (route) =>
    route.fulfill({
      json: {
        results: widgets.map((w) => ({
          widgetId: w.id,
          columns: [{ name: 'value', type: 'number' }],
          rows: [[1]],
          filterNotes: [],
        })),
      },
    }),
  );
  await page.route('**/api/dashboards/d1/layout', (route) => {
    saves.push(route.request().postDataJSON());
    return route.fulfill({ status: 204 });
  });
  return saves;
}

async function tabTo(page: Page, target: Locator) {
  for (let i = 0; i < 30; i++) {
    if (await target.evaluate((el) => el === document.activeElement)) return;
    await page.keyboard.press('Tab');
  }
  await expect(target).toBeFocused();
}

// The grid animates a dropped item for 200 ms. Loop until its grid item has no animation left: a retargeted
// transition cancels the old animation and starts a new one. No subtree: infinite animations inside the widget never finish.
async function settledBox(target: Locator) {
  await target.evaluate(async (el) => {
    const item = el.closest('.react-grid-item') ?? el;
    let running: Animation[];
    // A cancelled animation rejects `finished`; that also means it stopped.
    while ((running = item.getAnimations()).length) await Promise.allSettled(running.map((a) => a.finished));
  });
  return (await target.boundingBox())!;
}

const moved = (saves: Record<string, number | string>[][]) => saves.at(-1)?.find((l) => l.widgetId === 'w1');

test('[REQ-026] [REQ-076] keyboard alone moves and resizes a widget and saves the same layout as the mouse', async ({
  page,
}) => {
  const saves = await mockDashboard(page, true);
  await page.goto('/dashboards/d1');
  await expect(page.getByText('Loading the widget data')).toHaveCount(0);
  await page.getByRole('button', { name: 'Arrange' }).click();
  const controls = page.getByRole('group', {
    name: 'Layout controls for Hours billed',
  });

  // Keyboard: real Tab presses reach the controls, then Enter and Space activate buttons.
  await tabTo(page, controls.getByRole('button', { name: 'Move right' }));
  await page.keyboard.press('Enter');
  await expect.poll(() => moved(saves)).toMatchObject({ x: 1, y: 0, w: 4, h: 3 });
  await tabTo(page, controls.getByRole('button', { name: 'Make taller' }));
  await page.keyboard.press('Space');
  await expect.poll(() => moved(saves)).toMatchObject({ x: 1, y: 0, w: 4, h: 4 });
  await expect(page.getByRole('region', { name: 'Dashboard widgets' }).getByRole('status')).toContainText(
    'Layout saved.',
  );
  const keyboardResult = moved(saves);

  // Mouse: reload and drag the widget one column right, then resize it one row taller.
  saves.length = 0;
  await page.reload();
  await expect(page.getByText('Loading the widget data')).toHaveCount(0);
  const frame = page.getByRole('article', { name: 'Hours billed' });
  // Measure the grid steps from the grid items: two widgets side by side, 4 columns apart.
  const item = (name: string) => page.locator('.react-grid-item', { has: page.getByRole('article', { name }) });
  const first = await settledBox(item('Hours billed'));
  const second = await settledBox(item('Open projects'));
  const gutter = second.x - (first.x + first.width);
  const colStep = (second.x - first.x) / 4;
  const rowStep = (first.height + gutter) / 3;
  const box = await settledBox(item('Hours billed'));
  // Drag 0.75 of a step: far from the 0.5 rounding threshold of the grid.
  await page.mouse.move(box.x + 20, box.y + box.height - 20);
  await page.mouse.down();
  await page.mouse.move(box.x + 20 + colStep * 0.75, box.y + box.height - 20, { steps: 8 });
  await page.mouse.up();
  await expect.poll(() => moved(saves)).toMatchObject({ x: 1, y: 0 });
  const handle = page.locator('.react-grid-item', { has: frame }).locator('.react-resizable-handle');
  // hover() waits until the handle is stable and receives the pointer; read the press point after it.
  await handle.hover();
  const hb = (await handle.boundingBox())!;
  await page.mouse.move(hb.x + 10, hb.y + 10);
  await page.mouse.down();
  await page.mouse.move(hb.x + 10, hb.y + 10 + rowStep * 0.75, { steps: 8 });
  await page.mouse.up();
  await expect.poll(() => moved(saves)).toEqual(keyboardResult);
});

test('[REQ-026] a view-only dashboard shows no move or resize control', async ({ page }) => {
  await mockDashboard(page, false);
  await page.goto('/dashboards/d1');
  await expect(page.getByRole('heading', { level: 2, name: 'Hours billed' })).toBeVisible();
  // Only the drill-down value buttons (AIAD-195) may be in the grid; no layout control.
  await expect(page.getByRole('region', { name: 'Dashboard widgets' }).getByRole('button', { name: /^(?!.*show records)/i })).toHaveCount(0);
  await expect(page.locator('.react-resizable-handle').first()).toBeHidden();
});
