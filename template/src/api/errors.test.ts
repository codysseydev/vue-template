import { describe, expect, it } from 'vitest';

import { ApiError, describeApiError } from './errors';

describe('describeApiError', () => {
  it('says the server could not be reached for a network error', () => {
    const error = new ApiError('network', 'x', { status: 0 });

    expect(describeApiError(error)).toBe(
      'The server could not be reached. Check your connection and try again.',
    );
  });

  it('asks the reader to wait after a 429', () => {
    const error = new ApiError('http', 'x', { status: 429 });

    expect(describeApiError(error)).toBe('Too many requests. Wait a moment and try again.');
  });

  it('shows the generic sentence, never the message of the API', () => {
    const error = new ApiError('http', 'x', { status: 500, body: { message: 'SQLSTATE[42S02]' } });

    expect(describeApiError(error)).toBe('Something went wrong. Please try again.');
    expect(describeApiError(new Error('boom'))).toBe('Something went wrong. Please try again.');
  });
});
