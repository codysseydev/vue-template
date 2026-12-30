import { createMemoryHistory } from 'vue-router';
import { describe, expect, it } from 'vitest';

import product from '../config/product.json';

import { createAppRouter } from './index';

function routerAt(path: string) {
  const router = createAppRouter(createMemoryHistory());
  return router.push(path).then(() => router);
}

describe('the app router', () => {
  it('redirects the start page to the health page', async () => {
    const router = await routerAt('/');

    expect(router.currentRoute.value.fullPath).toBe('/health');
    expect(router.currentRoute.value.name).toBe('health');
  });

  it('shows the not-found page for an unknown address and keeps the address', async () => {
    const router = await routerAt('/no/such/page');

    expect(router.currentRoute.value.name).toBe('not-found');
    expect(router.currentRoute.value.fullPath).toBe('/no/such/page');
  });

  it('puts the page title before the product name in the document title', async () => {
    await routerAt('/health');
    expect(document.title).toBe(`API health | ${product.name}`);

    await routerAt('/missing');
    expect(document.title).toBe(`Page not found | ${product.name}`);
  });
});
