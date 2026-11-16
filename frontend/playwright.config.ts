import { defineConfig, devices } from '@playwright/test';

// E2E_BASE_URL points the tests at a running stack (Compose, Dev) instead of vite preview.
const baseURL = process.env.E2E_BASE_URL;
const viewport = { width: 1280, height: 800 };

// Edge uses the Chromium engine, so the chromium project covers Edge and Chrome.
export default defineConfig({
  testDir: './e2e',
  forbidOnly: !!process.env.CI,
  reporter: 'list',
  use: { baseURL: baseURL ?? 'http://localhost:4173' },
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'], viewport } },
    { name: 'firefox', use: { ...devices['Desktop Firefox'], viewport } },
  ],
  webServer: baseURL
    ? undefined
    : {
        command: 'npm run build && npx vite preview --port 4173 --strictPort',
        url: 'http://localhost:4173',
        reuseExistingServer: !process.env.CI,
      },
});
