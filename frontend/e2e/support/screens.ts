import { expect, type Page } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

export const SCREEN_SIZES = [
  { width: 1280, height: 800 },
  { width: 1536, height: 900 },
];

// Full-page PNGs at both design widths, saved to test-results/screens/<name>-<width>x<height>.png.
export async function saveScreens(page: Page, name: string) {
  for (const size of SCREEN_SIZES) {
    await page.setViewportSize(size);
    // Let size-observing layouts (the dashboard grid) settle before the shot.
    await page.waitForTimeout(500);
    await page.screenshot({ path: `test-results/screens/${name}-${size.width}x${size.height}.png`, fullPage: true });
  }
}

// REQ-076: no serious or critical axe violation on the page as rendered.
export async function checkAxe(page: Page) {
  const { violations } = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  expect(violations.filter((v) => v.impact === 'serious' || v.impact === 'critical')).toEqual([]);
}
