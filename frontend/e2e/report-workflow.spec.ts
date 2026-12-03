// E2E-06 to E2E-09: the main workflow, from a raw report to a finished,
// edited report (US-04, US-32, US-08 to US-17, US-23 to US-25, NFR-05,
// NFR-12). The server has no model key, so analysis takes its fallback and
// marks every extracted field Missing; triage, masking and the report
// template run for real.

import { expect, test } from '@playwright/test';
import { BUG_TEXT, signUpViaApi, submitReportViaUi } from './helpers';

test.beforeEach(async ({ page }) => {
  await signUpViaApi(page);
});

test('E2E-06 a report is submitted, stored unchanged and listed in history', async ({ page }) => {
  const logs = 'TypeError: Cannot read properties of undefined\n    at login.js:42';
  const id = await submitReportViaUi(page, BUG_TEXT, logs);

  await page.getByRole('link', { name: 'View report' }).click();
  await expect(page).toHaveURL(new RegExp(`/reports/${id}$`));
  await expect(page.getByText(BUG_TEXT)).toBeVisible();
  await expect(page.locator('pre', { hasText: 'at login.js:42' })).toBeVisible();
  await expect(page.getByText(/Not yet triaged · Draft/)).toBeVisible();

  await page
    .getByRole('navigation', { name: 'Main' })
    .first()
    .getByRole('link', { name: 'History' })
    .click();
  await expect(page.getByRole('link', { name: /Untitled report/ })).toHaveCount(1);
});

test('E2E-07 secrets are masked before analysis, and the person can correct the masking', async ({
  page,
}) => {
  const id = await submitReportViaUi(page, BUG_TEXT);
  await page.goto(`/reports/${id}`);
  await page.getByRole('link', { name: 'Analyse' }).click();

  await expect(page.getByRole('heading', { name: 'Review before analysis' })).toBeVisible();
  const preview = page.locator('pre');
  await expect(preview).toContainText('[masked]');
  await expect(preview).not.toContainText('hunter22');
  await expect(preview).not.toContainText('reporter@example.com');

  // Mask one more value by hand; it is listed under "Marked by you".
  await page.getByLabel('Mask something else').fill('Chrome');
  await page.getByRole('button', { name: 'Mask', exact: true }).click();
  await expect(page.getByText('Marked by you')).toBeVisible();

  let analyzeBody: unknown = null;
  page.on('request', (request) => {
    if (request.method() === 'POST' && request.url().endsWith(`/api/reports/${id}/analyze`)) {
      analyzeBody = request.postDataJSON();
    }
  });
  await page.getByRole('button', { name: 'Run analysis' }).click();

  await expect(page).toHaveURL(new RegExp(`/reports/${id}/analysis$`));
  expect(JSON.stringify(analyzeBody)).toContain('Chrome');
  await expect(page.getByRole('heading', { name: 'Extracted fields' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Still missing' })).toBeVisible();
});

test('E2E-08 triage is suggested with reasons, and a person can override it', async ({ page }) => {
  const id = await submitReportViaUi(page, BUG_TEXT);
  await page.goto(`/reports/${id}/mask`);
  await page.getByRole('button', { name: 'Run analysis' }).click();
  await expect(page).toHaveURL(new RegExp(`/reports/${id}/analysis$`));

  await page.goto(`/reports/${id}/triage`);
  await expect(page.getByRole('heading', { name: 'Suggested triage' })).toBeVisible();

  const severity = page.getByLabel('Severity');
  await expect(severity).toHaveValue('High');
  await expect(page.getByText('Why: Mentions "crashes", so High')).toBeVisible();
  await expect(page.getByLabel('Reproducibility')).toHaveValue('Sometimes');

  await severity.selectOption('Low');
  await expect(page.getByText('Changed by you')).toBeVisible();
  await expect(page.getByText(/Suggested High:/)).toBeVisible();

  // The override is saved on the server, not just on screen.
  await page.reload();
  await expect(page.getByLabel('Severity')).toHaveValue('Low');
});

test('E2E-09 the generated report follows the template and can be edited and reset', async ({
  page,
}) => {
  const id = await submitReportViaUi(page, BUG_TEXT);
  await page.goto(`/reports/${id}/mask`);
  await page.getByRole('button', { name: 'Run analysis' }).click();
  await expect(page).toHaveURL(new RegExp(`/reports/${id}/analysis$`));

  await page.goto(`/reports/${id}/report`);
  await expect(page.getByRole('heading', { name: 'Report', exact: true })).toBeVisible();
  await expect(page.locator('article h2')).toHaveCount(13);
  await expect(page.getByText('Before you share this report')).toBeVisible();

  await page.getByRole('button', { name: 'Edit Summary' }).click();
  await page.getByLabel('Summary', { exact: true }).fill('Login crashes after a wrong password.');
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(page.getByText('Login crashes after a wrong password.')).toBeVisible();

  await page.reload();
  await expect(page.getByText('Login crashes after a wrong password.')).toBeVisible();

  await page.getByRole('button', { name: 'Reset Summary to suggested' }).click();
  await expect(page.getByText('Login crashes after a wrong password.')).toHaveCount(0);

  await page.getByRole('button', { name: 'Mark as reviewed' }).click();
  await expect(page.getByText('Status: Reviewed')).toBeVisible();
});
