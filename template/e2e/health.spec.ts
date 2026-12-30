import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

import { answerWithFailure, answerWithReport, stubHealth } from './support/stubApi';

test('the start page sends visitors to the health page, which shows the report', async ({
  page,
}) => {
  await stubHealth(page, answerWithReport);

  await page.goto('/');

  await expect(page).toHaveURL('/health');
  await expect(page.getByRole('heading', { level: 1, name: 'API health' })).toBeVisible();
  await expect(page.getByText('Stub API on testing: database reachable')).toBeVisible();
  await expect(page.locator('main')).toHaveCount(1);
  await expect(page).toHaveTitle(/^API health \| /);
});

test('the health page shows an error with a retry, and the report after the retry succeeds', async ({
  page,
}) => {
  let isApiDown = true;
  const requests = await stubHealth(page, (route) =>
    isApiDown ? answerWithFailure(route) : answerWithReport(route),
  );

  await page.goto('/health');

  const alert = page.getByRole('alert');
  await expect(alert).toContainText('Something went wrong. Please try again.');
  await expect(alert).not.toContainText('SQLSTATE');

  isApiDown = false;
  await alert.getByRole('button', { name: 'Try again' }).click();

  await expect(page.getByText('Stub API on testing: database reachable')).toBeVisible();
  await expect(page.getByRole('alert')).toHaveCount(0);
  expect(requests.length).toBeGreaterThan(1);
});

test('the details button opens and closes the details', async ({ page }) => {
  await stubHealth(page, answerWithReport);
  await page.goto('/health');

  const toggle = page.getByRole('button', { name: 'Show details' });
  await expect(toggle).toHaveAttribute('aria-expanded', 'false');
  await toggle.click();

  await expect(page.getByRole('button', { name: 'Hide details' })).toHaveAttribute(
    'aria-expanded',
    'true',
  );
  await expect(page.getByText('Environment')).toBeVisible();
});

test('an unknown address shows the not-found page', async ({ page }) => {
  await stubHealth(page, answerWithReport);

  await page.goto('/no/such/page');

  await expect(page.getByRole('heading', { level: 1, name: 'Page not found' })).toBeVisible();
  await expect(page.locator('main')).toHaveCount(1);
  await page.getByRole('link', { name: 'Go to the start page' }).click();
  await expect(page).toHaveURL('/health');
});

test('the health page has no automatically detectable accessibility violations', async ({
  page,
}) => {
  await stubHealth(page, answerWithReport);
  await page.goto('/health');
  await expect(page.getByText('Stub API on testing: database reachable')).toBeVisible();

  const results = await new AxeBuilder({ page }).analyze();

  expect(results.violations).toEqual([]);
});

test('a build that is not the production site keeps crawlers out', async ({ page, request }) => {
  await stubHealth(page, answerWithReport);
  await page.goto('/health');

  await expect(page.locator('meta[name="robots"]')).toHaveAttribute('content', 'noindex, nofollow');
  const robots = await request.get('/robots.txt');
  expect(await robots.text()).toBe('User-agent: *\nDisallow: /\n');
});
