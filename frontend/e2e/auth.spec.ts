// E2E-01 to E2E-05: accounts and sessions (US-01, US-03, NFR-03).

import { expect, test } from '@playwright/test';
import { PASSWORD, signUpViaApi, uniqueEmail } from './helpers';

test('E2E-01 a visitor registers, signs in, sees the dashboard and signs out', async ({ page }) => {
  const email = uniqueEmail('newcomer');

  await page.goto('/register');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', { exact: true }).fill(PASSWORD);
  await page.getByLabel('Confirm Password').fill(PASSWORD);
  await page.getByRole('button', { name: 'Create account' }).click();

  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole('status')).toHaveText('Account created. Sign in to continue.');

  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', { exact: true }).fill(PASSWORD);
  await page.getByRole('button', { name: 'Sign in' }).click();

  const name = email.split('@')[0];
  await expect(page.getByRole('heading', { name: `Welcome back, ${name}` })).toBeVisible();

  await page.getByRole('button', { name: 'Sign out' }).click();
  await expect(page).toHaveURL(/\/welcome$/);

  // The session really ended: a protected page now sends the visitor to sign in.
  await page.goto('/reports');
  await expect(page).toHaveURL(/\/login$/);
});

test('E2E-02 a short password is refused before anything is sent', async ({ page }) => {
  let registerCalls = 0;
  page.on('request', (request) => {
    if (request.url().endsWith('/api/auth/register')) registerCalls += 1;
  });

  await page.goto('/register');
  await page.getByLabel('Email').fill(uniqueEmail());
  await page.getByLabel('Password', { exact: true }).fill('short7c');
  await page.getByLabel('Confirm Password').fill('short7c');
  await page.getByRole('button', { name: 'Create account' }).click();

  await expect(page.locator('#password-error')).toBeVisible();
  await expect(page).toHaveURL(/\/register$/);
  expect(registerCalls).toBe(0);
});

test('E2E-03 wrong credentials give one generic message', async ({ page }) => {
  const email = uniqueEmail('known');
  const registered = await page.request.post('/api/auth/register', {
    data: { email, password: PASSWORD },
  });
  expect(registered.status()).toBe(201);

  await page.goto('/login');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', { exact: true }).fill('not-the-right-password');
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByText('Invalid email or password')).toBeVisible();

  await page.getByLabel('Email').fill(uniqueEmail('nobody'));
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByText('Invalid email or password')).toBeVisible();
  await expect(page).toHaveURL(/\/login$/);
});

test('E2E-04 signed-out visitors cannot reach the app', async ({ page }) => {
  await page.goto('/');
  await expect(page).toHaveURL(/\/welcome$/);

  await page.goto('/reports/new');
  await expect(page).toHaveURL(/\/login$/);

  await page.goto('/analytics');
  await expect(page).toHaveURL(/\/login$/);
});

test('E2E-05 an ordinary user has no Admin link and is turned away from /admin', async ({
  page,
}) => {
  await signUpViaApi(page);
  await page.goto('/');
  await expect(page.getByRole('heading', { name: /Welcome back/ })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Admin' })).toHaveCount(0);

  await page.goto('/admin');
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole('heading', { name: /Welcome back/ })).toBeVisible();
});
