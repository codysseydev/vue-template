import { createRouter, createWebHistory } from 'vue-router';
import type { RouterHistory } from 'vue-router';

import product from '../config/product.json';

declare module 'vue-router' {
  // oxlint-disable-next-line typescript/consistent-type-definitions -- declaration merging only
  interface RouteMeta {
    // The page title, shown before the product name in the document title.
    title?: string;
  }
}

export function createAppRouter(history: RouterHistory = createWebHistory()) {
  const router = createRouter({
    history,
    routes: [
      { path: '/', name: 'home', redirect: { name: 'health' } },
      {
        path: '/health',
        name: 'health',
        component: () => import('../features/health/HealthPage.vue'),
        meta: { title: 'API health' },
      },
      {
        path: '/:pathMatch(.*)*',
        name: 'not-found',
        component: () => import('../pages/NotFoundPage.vue'),
        meta: { title: 'Page not found' },
      },
    ],
  });

  router.afterEach((to) => {
    document.title =
      to.meta.title === undefined ? product.name : `${to.meta.title} | ${product.name}`;
  });

  return router;
}
