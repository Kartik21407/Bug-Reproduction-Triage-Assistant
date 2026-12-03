// Shared steps for the end-to-end tests. Every test creates its own user
// with a unique email, so no test depends on data left by another and the
// suite can run in any order.

import { expect, type Page } from '@playwright/test';

export const PASSWORD = 'correct-horse-battery-9';

export const BUG_TEXT =
  'The login page crashes when I enter a wrong password. It happens sometimes on Chrome. ' +
  'My account is reporter@example.com and I typed password=hunter22 before it crashed.';

let counter = 0;

/** A fresh email address per call, unique across runs and browsers. */
export function uniqueEmail(prefix = 'user'): string {
  counter += 1;
  return `${prefix}.${Date.now()}.${counter}.${Math.random().toString(36).slice(2, 8)}@example.com`;
}

/** Registers and signs in through the API, which shares its cookies with
 * the page. Used where signing up is setup, not the behaviour under test. */
export async function signUpViaApi(page: Page, email = uniqueEmail()): Promise<string> {
  const registered = await page.request.post('/api/auth/register', {
    data: { email, password: PASSWORD },
  });
  expect(registered.status()).toBe(201);
  const signedIn = await page.request.post('/api/auth/login', {
    data: { email, password: PASSWORD },
  });
  expect(signedIn.ok()).toBeTruthy();
  return email;
}

/** Creates a report through the API and returns its id. */
export async function createReportViaApi(page: Page, text: string): Promise<string> {
  const response = await page.request.post('/api/reports', { data: { original_text: text } });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { id: string };
  return body.id;
}

/** Submits a report through the New report form and returns its id. */
export async function submitReportViaUi(page: Page, text: string, logs = ''): Promise<string> {
  await page.goto('/reports/new');
  await page.getByLabel('Bug description').fill(text);
  if (logs) await page.getByLabel('Logs').fill(logs);
  await page.getByRole('button', { name: 'Submit' }).click();
  await expect(page.getByRole('status')).toContainText('Report submitted.');
  const href = await page.getByRole('link', { name: 'View report' }).getAttribute('href');
  const id = href?.split('/').pop();
  expect(id).toBeTruthy();
  return id as string;
}
