import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query';
import { createPinia } from 'pinia';
import type { GlobalMountOptions } from '@vue/test-utils';

export function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status });
}

// An item of a list the test knows is long enough, without a `noUncheckedIndexedAccess` guard at each call.
export function at<T>(items: readonly T[], index: number): T {
  const item = items[index];
  if (item === undefined) throw new Error(`The list has no item at index ${index}.`);
  return item;
}

// The plugins a page needs, with a query client that does not retry, so a failed request ends the test fast.
export function appPlugins(): NonNullable<GlobalMountOptions['plugins']> {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return [createPinia(), [VueQueryPlugin, { queryClient }]];
}
