import type * as z from 'zod';

import { env } from '../config/env';

import { CSRF_COOKIE_NAME, CSRF_FAILURE_STATUS, CSRF_HEADER_NAME, getCookie } from './csrf';
import { ApiError, isAbortError, parseApiErrorBody } from './errors';
import type { ApiErrorBody } from './errors';
import { API_ROUTES } from './routes';

type RequestOptions = { signal?: AbortSignal };

// An abort is the caller's own decision: it passes through, so it never reads as an unreachable API.
function toNetworkError(error: unknown): unknown {
  if (isAbortError(error)) return error;
  return new ApiError('network', 'The API could not be reached.', { status: 0, cause: error });
}

// An empty body (a 204) reads as `null`, so a call whose schema is `z.null()` gets a value and not a parse error.
async function readBody(response: Response): Promise<unknown> {
  let text: string;
  try {
    text = await response.text();
  } catch (error) {
    throw toNetworkError(error);
  }
  try {
    return JSON.parse(text === '' ? 'null' : text);
  } catch (error) {
    throw new ApiError('invalid-response', 'The API sent a body that is not JSON.', {
      status: response.status,
      cause: error,
    });
  }
}

async function readErrorBody(response: Response): Promise<ApiErrorBody> {
  try {
    return parseApiErrorBody(await response.json());
  } catch (error) {
    if (isAbortError(error)) throw error;
    // Safe to ignore: an empty body, an HTML page or a dropped connection. The status still reaches the caller.
    return {};
  }
}

async function toHttpError(response: Response): Promise<ApiError> {
  return new ApiError('http', `The API answered ${response.status}.`, {
    status: response.status,
    body: await readErrorBody(response),
  });
}

async function fetchApi(path: string, init: RequestInit): Promise<Response> {
  try {
    // The session lives in the API's HttpOnly cookie, so every request carries cookies.
    return await fetch(`${env.apiBaseUrl}${path}`, { ...init, credentials: 'include' });
  } catch (error) {
    throw toNetworkError(error);
  }
}

async function send<S extends z.ZodType>(
  method: string,
  path: string,
  body: unknown,
  schema: S,
  options: RequestOptions,
  hasReplayed: boolean,
): Promise<z.output<S>> {
  const headers = new Headers({ Accept: 'application/json' });
  if (body !== undefined) {
    headers.set('Content-Type', 'application/json');
  }
  // The CSRF cookie is not a session credential: script reads it on purpose.
  const csrfToken = getCookie(CSRF_COOKIE_NAME);
  if (csrfToken !== null) {
    headers.set(CSRF_HEADER_NAME, csrfToken);
  }

  const response = await fetchApi(path, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
    signal: options.signal,
  });

  // After a CSRF failure: fetch a fresh CSRF cookie once and replay. The flag makes a second failure reject.
  if (response.status === CSRF_FAILURE_STATUS && !hasReplayed) {
    // Safe to ignore: nothing reads this body, and a failed cancel of it changes nothing about the replay.
    await response.body?.cancel().catch(() => undefined);
    const csrfResponse = await fetchApi(API_ROUTES.csrfCookie, { signal: options.signal });
    if (!csrfResponse.ok) throw await toHttpError(csrfResponse);
    return send(method, path, body, schema, options, true);
  }
  if (!response.ok) {
    throw await toHttpError(response);
  }

  const parsed = schema.safeParse(await readBody(response));
  if (!parsed.success) {
    throw new ApiError('invalid-response', 'The API sent a body in an unexpected shape.', {
      status: response.status,
      cause: parsed.error,
    });
  }
  return parsed.data;
}

// The one browser client of the API: base URL from the env module, cookies on every request. The caller
// passes the schema of the reply, so the body is checked once, here, and the result is typed from it.
export const apiClient = {
  get: <S extends z.ZodType>(path: string, schema: S, options: RequestOptions = {}) =>
    send('GET', path, undefined, schema, options, false),
  post: <S extends z.ZodType>(
    path: string,
    body: unknown,
    schema: S,
    options: RequestOptions = {},
  ) => send('POST', path, body, schema, options, false),
  put: <S extends z.ZodType>(
    path: string,
    body: unknown,
    schema: S,
    options: RequestOptions = {},
  ) => send('PUT', path, body, schema, options, false),
  patch: <S extends z.ZodType>(
    path: string,
    body: unknown,
    schema: S,
    options: RequestOptions = {},
  ) => send('PATCH', path, body, schema, options, false),
  delete: <S extends z.ZodType>(path: string, schema: S, options: RequestOptions = {}) =>
    send('DELETE', path, undefined, schema, options, false),
};
