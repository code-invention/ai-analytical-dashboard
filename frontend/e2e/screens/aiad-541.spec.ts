import { expect, test } from '@playwright/test';
import { checkAxe } from '../support/screens';

// AIAD-541: the contrast scan reads the colours that a page keeps, not the colours of a fade.
// `steps(1, jump-both)` holds the middle colours for the full time of the fade, so a scan in the fade
// always meets grey text on a lighter grey button (a contrast of about 1.3).
const page541 = (textColour: string) => `<!doctype html>
<html lang="en">
  <head>
    <title>Contrast scan</title>
    <style>
      button { color: #1a1a1a; background-color: #ffffff; border: 0; transition: color 1500ms steps(1, jump-both), background-color 1500ms steps(1, jump-both); }
      button.pressed { color: #ffffff; background-color: #404040; }
      p { color: ${textColour}; background-color: #ffffff; }
    </style>
  </head>
  <body>
    <main>
      <h1>Contrast scan</h1>
      <button type="button">Arrange</button>
      <p>Text</p>
    </main>
  </body>
</html>`;

test('[REQ-076] the contrast scan waits until a colour fade has ended', async ({ page }) => {
  await page.setContent(page541('#1a1a1a'));
  await page.getByRole('button', { name: 'Arrange' }).evaluate((button) => button.classList.add('pressed'));
  await checkAxe(page);
});

test('[REQ-076] the contrast scan still fails on a colour that the page keeps', async ({ page }) => {
  await page.setContent(page541('#c8c8c8'));
  // The error must be the contrast finding, not a time-out of the wait.
  await expect(checkAxe(page)).rejects.toThrow(/color-contrast/);
});
