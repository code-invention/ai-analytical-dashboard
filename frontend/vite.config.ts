import path from 'node:path';
import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': path.resolve(import.meta.dirname, 'src') } },
  build: {
    // The CSP allows font-src 'self' only, so fonts must stay files and never become data: URIs.
    assetsInlineLimit: (file) => (/.woff2?$/.test(file) ? false : undefined),
  },
  test: {
    environment: 'jsdom',
    globals: true,
    // See src/test-setup.ts: under a loaded machine a test with many user events needs more than the 5 s default.
    testTimeout: 15_000,
    hookTimeout: 60_000,
    setupFiles: ['./src/test-setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
    coverage: {
      provider: 'v8',
      reporter: ['text', 'cobertura'],
      thresholds: { lines: 80, statements: 80, functions: 80, branches: 80 },
      include: ['src/**/*.{ts,tsx}'],
      exclude: ['src/**/*.test.{ts,tsx}', 'src/test-setup.ts', 'src/main.tsx', 'src/vite-env.d.ts'],
    },
  },
});
