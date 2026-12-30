import type { Page, Route } from '@playwright/test';

const API_URL = 'http://api.example.invalid';
const SITE_ORIGIN = 'http://127.0.0.1:3100';

// The API is another origin and the client sends cookies, so the browser wants these headers on every reply.
const CORS_HEADERS = {
  'access-control-allow-origin': SITE_ORIGIN,
  'access-control-allow-credentials': 'true',
};

const healthReport = {
  data: { app: 'Stub API', environment: 'testing', database_reachable: true },
};

type Handler = (route: Route) => Promise<void>;

// Answers `GET /api/health/status` with the handler and aborts every other request to the API, so a
// test never depends on a server. The routes of a page match last-registered first.
export async function stubHealth(page: Page, handler: Handler): Promise<string[]> {
  const paths: string[] = [];
  await page.route(`${API_URL}/**`, (route) => route.abort('connectionrefused'));
  await page.route(`${API_URL}/api/health/status`, async (route) => {
    paths.push(new URL(route.request().url()).pathname);
    await handler(route);
  });
  return paths;
}

export const answerWithReport: Handler = (route) =>
  route.fulfill({ status: 200, json: healthReport, headers: CORS_HEADERS });

export const answerWithFailure: Handler = (route) =>
  route.fulfill({
    status: 500,
    json: { message: 'SQLSTATE[HY000]: General error' },
    headers: CORS_HEADERS,
  });
