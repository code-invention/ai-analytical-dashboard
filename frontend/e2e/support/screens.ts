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
    // Wait until size-observing layouts (the dashboard grid) fill their container again and stop moving.
    await expect
      .poll(() =>
        page.evaluate(() => {
          const grid = document.querySelector<HTMLElement>('.react-grid-layout');
          if (!grid) return true;
          // The widest item edge reaches the container edge once the 200 ms item animation has ended.
          const edge = Math.max(...Array.from(grid.children, (c) => c.getBoundingClientRect().right));
          return Math.abs(edge - grid.getBoundingClientRect().right) < 2;
        }),
      )
      .toBe(true);
    await page.screenshot({ path: `test-results/screens/${name}-${size.width}x${size.height}.png`, fullPage: true });
  }
}

// REQ-076: no serious or critical axe violation on the page as rendered.
// The scan starts when no CSS transition runs. In a colour fade the contrast is low for a moment that no
// user reads, and a scan in that moment failed at random (AIAD-541).
export async function checkAxe(page: Page) {
  await expect
    .poll(() => page.evaluate(() => document.getAnimations().filter((a) => a instanceof CSSTransition).length))
    .toBe(0);
  const { violations } = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  expect(violations.filter((v) => v.impact === 'serious' || v.impact === 'critical')).toEqual([]);
}
