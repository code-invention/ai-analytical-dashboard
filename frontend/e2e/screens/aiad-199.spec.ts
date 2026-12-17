import { test, expect, type Page } from '@playwright/test';
import { checkAxe as axe } from '../support/screens';

// Axe crashes the Firefox page (AIAD-295): axe scans in Chromium only, as in the other specs.
const checkAxe = async (page: Page) => {
  if (page.context().browser()?.browserType().name() !== 'firefox') await axe(page);
};

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['management'] };
const UPLOAD_ID = '11111111-1111-4111-8111-111111111111';
const DATASET_ID = '22222222-2222-4222-8222-222222222222';
const WARNING = 'The header looks like personal data. Drop the column or check that it is allowed.';
const proposal = {
  uploadId: UPLOAD_ID,
  status: 'received',
  source: 'model',
  note: null,
  columns: [
    { index: 0, header: 'Order ID', name: 'order_id', type: 'integer', neverStore: false, warning: null },
    { index: 1, header: 'Customer email', name: 'customer_email', type: 'text', neverStore: true, warning: WARNING },
    { index: 2, header: 'Total', name: 'total', type: 'number', neverStore: false, warning: null },
  ],
};
// SAVE_SHOTS=1 writes the PR screenshots into the repository.
const shot = (page: Page, name: string) =>
  process.env.SAVE_SHOTS ? page.screenshot({ path: `../docs/design/screens/aiad-199/${name}.png`, fullPage: true }) : Promise.resolve(undefined);

async function mockApi(page: Page) {
  let mapped = false;
  const widgets: unknown[] = [];
  await page.route('**/api/me', (r) =>
    r.fulfill({ json: { userId: 'u1', name: 'Ada Lovelace', email: 'ada@example.test', roles: ['management'], activeTenant: tenant, tenants: [tenant] } }),
  );
  await page.route('**/api/freshness', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/clients**', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/auth/csrf', (r) => r.fulfill({ json: { token: 'x' } }));
  await page.route('**/api/uploads', (r) => r.fulfill({ status: 201, json: { id: UPLOAD_ID, fileName: 'orders.csv', sizeBytes: 40, status: 'received' } }));
  await page.route(`**/api/uploads/${UPLOAD_ID}/mapping-proposal`, (r) => r.fulfill({ json: proposal }));
  await page.route(`**/api/uploads/${UPLOAD_ID}/mapping`, (r) => {
    const { columns } = r.request().postDataJSON() as { columns: { name?: string }[] };
    // The first confirm has a bad name on the API side (a 422 with its column); the second saves.
    if (!mapped && columns[2].name === 'amount') {
      mapped = true;
      return r.fulfill({ json: { uploadId: UPLOAD_ID, status: 'loaded', datasetId: DATASET_ID, rows: 42, fileDeleted: true, columns: [], warnings: [{ index: 1, warning: WARNING }] } });
    }
    return r.fulfill({ status: 422, json: { detail: 'bad', errors: [{ loc: ['body', 'columns', '2', 'name'], msg: 'Choose another name for this column.' }] } });
  });
  await page.route('**/api/datasets', (r) =>
    r.fulfill({ json: mapped ? [{ id: DATASET_ID, name: 'orders (11111111)', uploadedAt: '2026-12-09T10:00:00Z', rowCount: 42, columns: [{ name: 'order_id', type: 'integer' }, { name: 'amount', type: 'number' }] }] : [] }),
  );
  await page.route('**/api/metrics', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/dashboards/d1', (r) => r.fulfill({ json: { id: 'd1', title: 'Sales', editable: true, widgets } }));
  await page.route('**/api/dashboards/d1/widgets', (r) => {
    widgets.push(r.request().postDataJSON());
    return r.fulfill({ status: 201, json: { id: 'w1' } });
  });
}

test('[REQ-046] [REQ-047] [REQ-049] [REQ-076] upload, edit, confirm, then pick the dataset in the add-widget dialog', async ({ page }) => {
  await mockApi(page);
  // The upload is a card of the Data sources page (Tech Lead, 2026-12-15).
  await page.goto('/admin/data-sources');
  await expect(page.getByRole('heading', { level: 2, name: 'Uploaded files' })).toBeVisible();
  await expect(page.getByText('No files', { exact: true })).toBeVisible();
  await checkAxe(page);
  await page.getByRole('button', { name: 'Upload a file' }).click();
  await expect(page.getByRole('heading', { name: 'Choose a file' })).toBeFocused();
  await checkAxe(page);
  await shot(page, '01-upload-step');
  await page.screenshot({ path: 'test-results/screens/aiad-199-upload-step.png' });

  // The file input is the real control behind the Browse files button: the keyboard reaches it and it shows a focus ring.
  await page.keyboard.press('Tab');
  await expect(page.getByLabel('Browse files')).toBeFocused();
  await page.getByLabel('Browse files').setInputFiles({ name: 'orders.csv', mimeType: 'text/csv', buffer: Buffer.from('a,b\n1,2\n') });
  await expect(page.getByText('orders.csv', { exact: true })).toBeVisible();
  await expect(page.getByText('8 B', { exact: true })).toBeVisible();
  await checkAxe(page);
  await page.screenshot({ path: 'test-results/screens/aiad-199-file-chosen.png' });
  await page.getByRole('button', { name: 'Upload file' }).click();
  await expect(page.getByRole('heading', { name: 'Check the columns' })).toBeFocused();
  await expect(page.getByText(WARNING)).toBeVisible();
  await checkAxe(page);

  // A first confirm: the API marks the column "total".
  await page.getByRole('button', { name: 'Confirm mapping' }).click();
  await expect(page.getByLabel('Name of column Total')).toHaveAttribute('aria-invalid', 'true');
  await expect(page.getByLabel('Name of column Total')).toBeFocused();
  await shot(page, '02-mapping-step-warning-and-error');
  await checkAxe(page);

  await page.getByLabel('Name of column Total').fill('amount');
  await page.getByRole('button', { name: 'Confirm mapping' }).click();
  await expect(page.getByRole('heading', { name: 'The dataset is saved' })).toBeFocused();
  await expect(page.getByText('42 rows saved.')).toBeVisible();
  await checkAxe(page);

  // Close (the footer button; the X of the dialog has the same name) shows the card again, with the figures of the new dataset; its list opens in a dialog.
  await page.getByRole('dialog').getByRole('button', { name: 'Close', exact: true }).last().click();
  await expect(page.getByRole('button', { name: 'Upload a file' })).toBeFocused();
  await expect(page.getByText('1 file', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'View files (1)' }).click();
  await expect(page.getByRole('table', { name: 'Datasets from uploaded files' }).getByRole('row', { name: /orders \(11111111\)/ })).toContainText('42');
  await checkAxe(page);
  await page.screenshot({ path: 'test-results/screens/aiad-199-list.png' });
  await page.getByRole('dialog').getByRole('button', { name: 'Close', exact: true }).last().click();
  await expect(page.getByRole('button', { name: 'View files (1)' })).toBeFocused();

  await page.goto('/dashboards/d1');
  await page.getByRole('button', { name: 'Add widget' }).click();
  // The dataset source is in the custom widget form; the ready widgets come first.
  await page.getByRole('button', { name: 'Custom widget' }).click();
  await page.getByLabel('Widget title').fill('Orders');
  await page.getByLabel('Uploaded dataset').check();
  await page.getByRole('combobox', { name: /^Dataset/ }).selectOption(DATASET_ID);
  await checkAxe(page);
  const saved = page.waitForRequest((req) => req.url().endsWith('/widgets') && req.method() === 'POST');
  await page.getByRole('dialog').getByRole('button', { name: 'Add widget' }).click();
  expect((await saved).postDataJSON().query).toEqual({ dataset: DATASET_ID });
});

test('[REQ-076] the mapping table stays usable at 200% zoom', async ({ browser, browserName }) => {
  test.skip(browserName !== 'chromium', 'Chromium screenshots only');
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  const context = await browser.newContext({ viewport: { width: 640, height: 400 }, deviceScaleFactor: 2 });
  const page = await context.newPage();
  await mockApi(page);
  await page.goto('/admin/data-sources');
  await page.getByRole('button', { name: 'Upload a file' }).click();
  await page.getByLabel('Browse files').setInputFiles({ name: 'orders.csv', mimeType: 'text/csv', buffer: Buffer.from('a,b\n') });
  await page.getByRole('button', { name: 'Upload file' }).click();
  const region = page.getByRole('region', { name: /scrolls sideways/ });
  await expect(region).toBeVisible();
  // The app lays out at 1280 px minimum (ADR-015), so the table fits; a narrower region scrolls inside its own labelled, focusable region.
  await expect(region).toHaveAttribute('tabindex', '0');
  await expect(page.getByLabel('Name of column Customer email')).toBeVisible();
  await shot(page, '03-mapping-step-zoom-200');
  await checkAxe(page);
  await context.close();
});
