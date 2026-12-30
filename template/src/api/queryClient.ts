import { QueryClient } from '@tanstack/vue-query';

import { ApiError, isAbortError } from './errors';

const MAX_RETRIES = 2;

// Never retry a cancelled request, or a 4xx (a 429 included): the same request fails the same way. Retry the
// rest twice.
export function shouldRetryQuery(failureCount: number, error: unknown): boolean {
  if (isAbortError(error)) return false;
  if (error instanceof ApiError && error.status >= 400 && error.status < 500) {
    return false;
  }
  return failureCount < MAX_RETRIES;
}

// 500 ms, then 1 s: a failed page shows its error state within about two seconds.
function retryDelay(failureCount: number): number {
  return Math.min(500 * 2 ** failureCount, 4000);
}

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: { queries: { retry: shouldRetryQuery, retryDelay } },
  });
}
