// E2E-10 to E2E-13: finding, changing and deleting reports, and keeping
// each user's reports private (US-04, US-06, US-07, US-02, NFR-15).

import { expect, test } from '@playwright/test';
import { createReportViaApi, signUpViaApi } from './helpers';

test('E2E-10 a too-short report is refused inline, and Clear asks first', async ({ page }) => {
  await signUpViaApi(page);
  let createCalls = 0;
  page.on('request', (request) => {
    if (request.method() === 'POST' && request.url().endsWith('/api/reports')) createCalls += 1;
  });

  await page.goto('/reports/new');
  const description = page.getByLabel('Bug description');
  await description.fill('too short');
  await page.getByRole('button', { name: 'Submit' }).click();
  await expect(page.locator('#original_text-error')).toBeVisible();
  expect(createCalls).toBe(0);

  // Cancel keeps the text; OK clears it.
  page.once('dialog', (dialog) => dialog.dismiss());
  await page.getByRole('button', { name: 'Clear' }).click();
  await expect(description).toHaveValue('too short');

  page.once('dialog', (dialog) => dialog.accept());
  await page.getByRole('button', { name: 'Clear' }).click();
  await expect(description).toHaveValue('');
});

test('E2E-11 history search finds reports by keyword, case-insensitively', async ({ page }) => {
  await signUpViaApi(page);
  await createReportViaApi(page, 'Checkout page shows a 100% discount on every order wrongly');
  await createReportViaApi(page, 'Profile photo upload fails on Safari with a blank error');

  await page.goto('/reports');
  const results = page.getByRole('link', { name: /Untitled report/ });
  await expect(results).toHaveCount(2);

  await page.getByLabel('Search').fill('SAFARI');
  await expect(results).toHaveCount(1);

  await page.getByLabel('Search').fill('nothing matches this phrase');
  await expect(results).toHaveCount(0);

  await page.getByLabel('Search').fill('');
  await expect(results).toHaveCount(2);
});

test('E2E-12 a report can be edited, and deleted only after confirming', async ({ page }) => {
  await signUpViaApi(page);
  const id = await createReportViaApi(page, 'The settings page freezes when I press save twice.');

  await page.goto(`/reports/${id}`);
  await page.getByRole('button', { name: 'Edit' }).click();
  await page
    .getByLabel('Bug description')
    .fill('The settings page freezes for 30 seconds on save.');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByText('The settings page freezes for 30 seconds on save.')).toBeVisible();

  page.once('dialog', (dialog) => dialog.dismiss());
  await page.getByRole('button', { name: 'Delete' }).click();
  await expect(page).toHaveURL(new RegExp(`/reports/${id}$`));

  page.once('dialog', (dialog) => dialog.accept());
  await page.getByRole('button', { name: 'Delete' }).click();
  await expect(page).toHaveURL(/\/reports$/);

  const gone = await page.request.get(`/api/reports/${id}`);
  expect(gone.status()).toBe(404);
});

test("E2E-13 one user cannot open another user's report", async ({ browser }) => {
  const owner = await browser.newContext();
  const ownerPage = await owner.newPage();
  await signUpViaApi(ownerPage);
  const id = await createReportViaApi(
    ownerPage,
    'Private bug: the invoice PDF shows the wrong tax.',
  );

  const intruder = await browser.newContext();
  const intruderPage = await intruder.newPage();
  await signUpViaApi(intruderPage);

  await intruderPage.goto(`/reports/${id}/report`);
  await expect(intruderPage.getByText('Report not found.')).toBeVisible();
  await expect(intruderPage.getByText('invoice PDF')).toHaveCount(0);

  const direct = await intruderPage.request.get(`/api/reports/${id}`);
  expect(direct.status()).toBe(404);

  await owner.close();
  await intruder.close();
});
