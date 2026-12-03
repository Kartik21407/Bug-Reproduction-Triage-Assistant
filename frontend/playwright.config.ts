// End-to-end GUI tests (docs/testing/gui-testing.md §7). Unlike the Vitest
// suites in src/tests/, which render one page in jsdom against a faked
// server, these drive the real app in real browsers (Chromium and Firefox)
// against the real FastAPI server and a real database.
//
// `npm run test:e2e` starts both servers itself:
//   - the backend, from backend/system_tests/e2e_server.py, on a fresh
//     throwaway SQLite file with no model key (analysis takes its fallback);
//   - the Vite dev server, proxying /api to that backend, exactly as in
//     local development.
// Set PYTHON if `python` on your PATH is not the backend's interpreter.

import { defineConfig, devices } from '@playwright/test';

const BACKEND_PORT = 8001;
const FRONTEND_PORT = 5174;
const python = process.env.PYTHON ?? 'python';

export default defineConfig({
  testDir: './e2e',
  // One worker: every test signs up its own user, so tests never share data,
  // but SQLite allows only one writer at a time.
  workers: 1,
  fullyParallel: false,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  timeout: 30_000,
  expect: { timeout: 10_000 },
  reporter: [
    ['list'],
    ['html', { open: 'never', outputFolder: 'playwright-report' }],
    ['json', { outputFile: 'test-results/playwright-results.json' }],
  ],
  use: {
    baseURL: `http://localhost:${FRONTEND_PORT}`,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
    { name: 'firefox', use: { ...devices['Desktop Firefox'] } },
  ],
  webServer: [
    {
      command: `${python} ../backend/system_tests/e2e_server.py --port ${BACKEND_PORT}`,
      url: `http://127.0.0.1:${BACKEND_PORT}/docs`,
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: `npx vite --port ${FRONTEND_PORT} --strictPort`,
      url: `http://localhost:${FRONTEND_PORT}`,
      env: { VITE_PROXY_TARGET: `http://127.0.0.1:${BACKEND_PORT}` },
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});
