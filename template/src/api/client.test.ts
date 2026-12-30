import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import * as z from 'zod';

import { at, jsonResponse } from '../../test/support/helpers';

import { apiClient } from './client';
import { ApiError } from './errors';

const fetchMock = vi.fn<typeof fetch>();
const anything = z.unknown();

function clearCookie(name: string) {
  document.cookie = `${name}=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/`;
}

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock);
});

afterEach(() => {
  fetchMock.mockReset();
  clearCookie('XSRF-TOKEN');
  clearCookie('XSRF-TOKEN-OLD');
});

function headerOfCall(index: number, name: string): string | null {
  return new Headers(at(fetchMock.mock.calls, index)[1]?.headers).get(name);
}

// A response whose body breaks off with `reason` while it is read.
function brokenResponse(reason: unknown, status: number): Response {
  const body = new ReadableStream({
    start(controller) {
      controller.error(reason);
    },
  });
  return new Response(body, { status });
}

const aborted = () => new DOMException('The operation was aborted.', 'AbortError');

describe('apiClient', () => {
  it('sends the request to the base URL with cookies and returns the parsed body', async () => {
    fetchMock.mockResolvedValue(jsonResponse({ data: { ok: true } }));

    const body = await apiClient.get(
      '/api/things',
      z.object({ data: z.object({ ok: z.boolean() }) }),
    );

    expect(body).toEqual({ data: { ok: true } });
    const [url, init] = at(fetchMock.mock.calls, 0);
    expect(url).toBe('http://api.test/api/things');
    expect(init?.credentials).toBe('include');
    expect(init?.method).toBe('GET');
  });

  it('copies the CSRF cookie into the CSRF header', async () => {
    document.cookie = 'XSRF-TOKEN=token%3D1; path=/';
    fetchMock.mockResolvedValue(jsonResponse({}));

    await apiClient.get('/api/things', anything);

    const headers = new Headers(at(fetchMock.mock.calls, 0)[1]?.headers);
    expect(headers.get('X-XSRF-TOKEN')).toBe('token=1');
  });

  it('sends no CSRF header when the cookie is absent', async () => {
    fetchMock.mockResolvedValue(jsonResponse({}));

    await apiClient.get('/api/things', anything);

    const headers = new Headers(at(fetchMock.mock.calls, 0)[1]?.headers);
    expect(headers.has('X-XSRF-TOKEN')).toBe(false);
  });

  it('sends a JSON body on a write', async () => {
    fetchMock.mockResolvedValue(jsonResponse({}, 201));

    await apiClient.post('/api/things', { name: 'a' }, anything);

    const init = at(fetchMock.mock.calls, 0)[1];
    expect(init?.method).toBe('POST');
    expect(init?.body).toBe('{"name":"a"}');
    expect(new Headers(init?.headers).get('Content-Type')).toBe('application/json');
  });

  it('fetches a fresh CSRF cookie once after a CSRF failure and replays the request', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({}, 419))
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(jsonResponse({ data: 'saved' }));

    const body = await apiClient.post('/api/things', { name: 'a' }, anything);

    expect(body).toEqual({ data: 'saved' });
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(at(fetchMock.mock.calls, 1)[0]).toBe('http://api.test/sanctum/csrf-cookie');
    expect(at(fetchMock.mock.calls, 1)[1]?.credentials).toBe('include');
    expect(at(fetchMock.mock.calls, 2)[0]).toBe('http://api.test/api/things');
  });

  it('rejects when the replay fails with a CSRF failure too', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({}, 419))
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(jsonResponse({}, 419));

    await expect(apiClient.post('/api/things', {}, anything)).rejects.toMatchObject({
      status: 419,
    });
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it('keeps the body of the second CSRF failure', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ code: 'first_failure' }, 419))
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(jsonResponse({ code: 'second_failure' }, 419));

    const failure = await apiClient
      .post('/api/things', {}, anything)
      .catch((error: unknown) => error);

    expect(failure).toMatchObject({ status: 419, body: { code: 'second_failure' } });
  });

  it('throws a network error when the CSRF cookie request cannot reach the API', async () => {
    const networkFailure = new TypeError('Failed to fetch');
    fetchMock.mockResolvedValueOnce(jsonResponse({}, 419)).mockRejectedValueOnce(networkFailure);

    const failure = await apiClient
      .post('/api/things', {}, anything)
      .catch((error: unknown) => error);

    expect(failure).toBeInstanceOf(ApiError);
    expect(failure).toMatchObject({ kind: 'network', status: 0, cause: networkFailure });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it('throws an ApiError with the status of a failed response', async () => {
    fetchMock.mockResolvedValue(jsonResponse({}, 404));

    const failure = await apiClient.get('/api/things', anything).catch((error: unknown) => error);

    expect(failure).toBeInstanceOf(ApiError);
    expect(failure).toMatchObject({ kind: 'http', status: 404 });
  });

  it('throws with status 0 and the cause when no response arrives', async () => {
    const networkFailure = new TypeError('Failed to fetch');
    fetchMock.mockRejectedValue(networkFailure);

    const failure = await apiClient.get('/api/things', anything).catch((error: unknown) => error);

    expect(failure).toMatchObject({ kind: 'network', status: 0, cause: networkFailure });
    expect(failure).toHaveProperty('body', {});
  });

  it.each([401, 409, 422, 429])('keeps the status and body of a %i', async (status) => {
    const sent = {
      message: 'The order is locked.',
      code: 'order_locked',
      errors: { starts_at: ['The start is in the past.'] },
    };
    fetchMock.mockResolvedValue(jsonResponse(sent, status));

    const failure = await apiClient.get('/api/things', anything).catch((error: unknown) => error);

    expect(failure).toBeInstanceOf(ApiError);
    expect(failure).toMatchObject({ status, message: `The API answered ${status}.` });
    expect(failure).toHaveProperty('body', sent);
  });

  it.each([
    ['an HTML page', '<html><body>Bad gateway</body></html>'],
    ['empty', ''],
    ['null', 'null'],
    ['a list', '["order_locked"]'],
    ['a string', '"order_locked"'],
  ])('reads no details from a failed response whose body is %s', async (_name, text) => {
    fetchMock.mockResolvedValue(new Response(text, { status: 502 }));

    const failure = await apiClient.get('/api/things', anything).catch((error: unknown) => error);

    expect(failure).toBeInstanceOf(ApiError);
    expect(failure).toMatchObject({ status: 502 });
    expect(failure).toHaveProperty('body', {});
  });

  it.each([
    [{ code: 'order_locked', errors: [] }, { code: 'order_locked' }],
    [{ code: 7, message: 'Locked.' }, { message: 'Locked.' }],
    [
      { message: null, errors: { starts_at: ['Required.'] } },
      { errors: { starts_at: ['Required.'] } },
    ],
  ])('keeps the well-formed parts of the body %j', async (sent, kept) => {
    fetchMock.mockResolvedValue(jsonResponse(sent, 422));

    const failure = await apiClient.get('/api/things', anything).catch((error: unknown) => error);

    expect(failure).toHaveProperty('body', kept);
  });

  it('keeps the status when the connection drops while the failed body is read', async () => {
    const brokenStream = new ReadableStream({
      start(controller) {
        controller.error(new TypeError('terminated'));
      },
    });
    fetchMock.mockResolvedValue(new Response(brokenStream, { status: 503 }));

    const failure = await apiClient.get('/api/things', anything).catch((error: unknown) => error);

    expect(failure).toMatchObject({ kind: 'http', status: 503 });
    expect(failure).toHaveProperty('body', {});
  });

  it('reads an empty body as null', async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));

    expect(await apiClient.delete('/api/things/1', z.null())).toBeNull();
  });

  it('throws an invalid-response error when the body is not JSON', async () => {
    fetchMock.mockResolvedValue(new Response('<html></html>', { status: 200 }));

    const failure = await apiClient.get('/api/things', anything).catch((error: unknown) => error);

    expect(failure).toMatchObject({ kind: 'invalid-response', status: 200 });
  });

  it('throws an invalid-response error when the body does not match the schema', async () => {
    fetchMock.mockResolvedValue(jsonResponse({ data: { ok: 'yes' } }));

    const failure = await apiClient
      .get('/api/things', z.object({ data: z.object({ ok: z.boolean() }) }))
      .catch((error: unknown) => error);

    expect(failure).toBeInstanceOf(ApiError);
    expect(failure).toMatchObject({ kind: 'invalid-response', status: 200 });
  });

  it('asks for JSON', async () => {
    fetchMock.mockResolvedValue(jsonResponse({}));

    await apiClient.get('/api/things', anything);

    expect(headerOfCall(0, 'Accept')).toBe('application/json');
  });

  it.each([
    ['POST', apiClient.post],
    ['PUT', apiClient.put],
    ['PATCH', apiClient.patch],
  ])('sends a %s with its JSON body', async (method, write) => {
    fetchMock.mockResolvedValue(jsonResponse({}));

    await write('/api/things/1', { name: 'a' }, anything);

    expect(at(fetchMock.mock.calls, 0)[1]).toMatchObject({ method, body: '{"name":"a"}' });
  });

  it('sends a DELETE with no body', async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));

    await apiClient.delete('/api/things/1', z.null());

    const init = at(fetchMock.mock.calls, 0)[1];
    expect(init?.method).toBe('DELETE');
    expect(init?.body).toBeUndefined();
  });

  it('passes the signal of the caller to the request, the cookie request and the replay', async () => {
    const { signal } = new AbortController();
    fetchMock
      .mockResolvedValueOnce(jsonResponse({}, 419))
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(jsonResponse({}));

    await apiClient.post('/api/things', {}, anything, { signal });

    expect(fetchMock.mock.calls.map(([, init]) => init?.signal)).toEqual([signal, signal, signal]);
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it('passes the abort of a request through unwrapped', async () => {
    const controller = new AbortController();
    fetchMock.mockImplementation(
      (_url, init) =>
        new Promise((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () => {
            reject(aborted());
          });
        }),
    );

    const call = apiClient.get('/api/things', anything, { signal: controller.signal });
    controller.abort();

    await expect(call).rejects.toMatchObject({ name: 'AbortError' });
    await expect(call).rejects.not.toBeInstanceOf(ApiError);
  });

  it('passes the abort of the CSRF cookie request through unwrapped', async () => {
    const abort = aborted();
    fetchMock.mockResolvedValueOnce(jsonResponse({}, 419)).mockRejectedValueOnce(abort);

    await expect(apiClient.post('/api/things', {}, anything)).rejects.toBe(abort);
  });

  it.each([200, 500])('passes an abort while the body of a %i is read through', async (status) => {
    const abort = aborted();
    fetchMock.mockResolvedValue(brokenResponse(abort, status));

    await expect(apiClient.get('/api/things', anything)).rejects.toBe(abort);
  });

  it('throws a network error when the body breaks off', async () => {
    const dropped = new TypeError('terminated');
    fetchMock.mockResolvedValue(brokenResponse(dropped, 200));

    const failure = await apiClient.get('/api/things', anything).catch((error: unknown) => error);

    expect(failure).toBeInstanceOf(ApiError);
    expect(failure).toMatchObject({ kind: 'network', status: 0, cause: dropped });
  });

  it.each(['GET', 'POST'] as const)(
    'sends a %s without the CSRF header when the cookie cannot be decoded',
    async (method) => {
      document.cookie = 'XSRF-TOKEN=%E0%A4%A; path=/';
      fetchMock.mockResolvedValue(jsonResponse({}));

      await (method === 'GET'
        ? apiClient.get('/api/things', anything)
        : apiClient.post('/api/things', {}, anything));

      expect(headerOfCall(0, 'X-XSRF-TOKEN')).toBeNull();
    },
  );

  it('does not take a cookie whose name only starts like the CSRF cookie', async () => {
    document.cookie = 'XSRF-TOKEN-OLD=stale; path=/';
    fetchMock.mockResolvedValue(jsonResponse({}));

    await apiClient.get('/api/things', anything);

    expect(headerOfCall(0, 'X-XSRF-TOKEN')).toBeNull();
  });

  it('replays with the CSRF cookie that the cookie request set', async () => {
    document.cookie = 'XSRF-TOKEN=expired; path=/';
    fetchMock
      .mockResolvedValueOnce(jsonResponse({}, 419))
      .mockImplementationOnce(() => {
        document.cookie = 'XSRF-TOKEN=fresh; path=/';
        return Promise.resolve(new Response(null, { status: 204 }));
      })
      .mockResolvedValueOnce(jsonResponse({}));

    await apiClient.post('/api/things', {}, anything);

    expect(headerOfCall(0, 'X-XSRF-TOKEN')).toBe('expired');
    expect(headerOfCall(2, 'X-XSRF-TOKEN')).toBe('fresh');
  });

  it('cancels the unread body of the CSRF failure before it replays', async () => {
    const cancel = vi.fn<() => void>();
    fetchMock
      .mockResolvedValueOnce(new Response(new ReadableStream({ cancel }), { status: 419 }))
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(jsonResponse({}));

    await apiClient.post('/api/things', {}, anything);

    expect(cancel).toHaveBeenCalledOnce();
  });

  it('replays when the body of the CSRF failure has already broken off', async () => {
    fetchMock
      .mockResolvedValueOnce(brokenResponse(new TypeError('terminated'), 419))
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(jsonResponse({ data: 'saved' }));

    await expect(apiClient.post('/api/things', {}, anything)).resolves.toEqual({ data: 'saved' });
  });

  it('throws the failure of the CSRF cookie request and does not replay', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({}, 419))
      .mockResolvedValueOnce(jsonResponse({ code: 'cookie_down' }, 500));

    const failure = await apiClient
      .post('/api/things', {}, anything)
      .catch((error: unknown) => error);

    expect(failure).toBeInstanceOf(ApiError);
    expect(failure).toMatchObject({ kind: 'http', status: 500, body: { code: 'cookie_down' } });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});
