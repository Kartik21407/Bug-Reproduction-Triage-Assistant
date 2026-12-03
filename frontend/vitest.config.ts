// Test settings. Vitest reads this file in preference to vite.config.*;
// it is kept apart from vite.config.ts so the build's `tsc -b`, which checks
// vite.config.ts only, never sees vitest's own copy of Vite's types.

import { configDefaults, defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
import path from 'node:path';

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { '@': path.resolve(__dirname, './src') },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: './src/tests/setup.ts',
    css: false,
    // e2e/ holds the Playwright browser tests (npm run test:e2e), not Vitest suites.
    exclude: [...configDefaults.exclude, 'e2e/**'],
    // `npm run test:coverage`: statement, branch, function and line
    // coverage of the application code, failing below 100%. The HTML report
    // is written to frontend/coverage/ (ignored by git).
    coverage: {
      provider: 'v8',
      include: ['src/**/*.{ts,tsx}'],
      exclude: ['src/tests/**', 'src/**/*.d.ts'],
      reporter: ['text', 'html', 'json-summary'],
      thresholds: { statements: 100, branches: 100, functions: 100, lines: 100 },
    },
  },
});
