import { afterEach, describe, expect, it, vi } from 'vitest';

import { ApiError } from './errors';
import { createQueryClient, shouldRetryQuery } from './queryClient';

describe('shouldRetryQuery', () => {
  it.each([400, 401, 404, 422, 429])('never retries a %i', (status) => {
    expect(shouldRetryQuery(0, new ApiError('http', 'x', { status }))).toBe(false);
  });

  it('retries a server error and a network failure twice', () => {
    const serverError = new ApiError('http', 'x', { status: 503 });
    const networkError = new ApiError('network', 'x', { status: 0 });

    expect(shouldRetryQuery(0, serverError)).toBe(true);
    expect(shouldRetryQuery(1, networkError)).toBe(true);
    expect(shouldRetryQuery(2, serverError)).toBe(false);
  });

  it('never retries a cancelled request', () => {
    expect(shouldRetryQuery(0, new DOMException('Aborted.', 'AbortError'))).toBe(false);
    expect(shouldRetryQuery(0, { name: 'AbortError' })).toBe(false);
  });
});

describe('createQueryClient', () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  // A query that asks for more retries than the default reaches the cap.
  it('waits at most four seconds between retries', async () => {
    vi.useFakeTimers();
    const queryFn = vi.fn<() => Promise<never>>(() =>
      Promise.reject(new ApiError('network', 'x', { status: 0 })),
    );
    const client = createQueryClient();

    const failure = client
      .fetchQuery({ queryKey: ['capped'], queryFn, retry: 5 })
      .catch((error: unknown) => error);
    await vi.advanceTimersByTimeAsync(500 + 1000 + 2000 + 4000 + 4000);

    expect(queryFn).toHaveBeenCalledTimes(6);
    await expect(failure).resolves.toBeInstanceOf(ApiError);
    client.clear();
  });
});
