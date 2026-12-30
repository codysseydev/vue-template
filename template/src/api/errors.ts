import * as z from 'zod';

// Each field is read on its own: PHP sends an empty map as `[]`, and that must not lose a valid `code`.
const apiErrorBodySchema = z.object({
  message: z.string().optional().catch(undefined),
  code: z.string().optional().catch(undefined),
  errors: z.record(z.string(), z.array(z.string())).optional().catch(undefined),
});

export type ApiErrorBody = z.infer<typeof apiErrorBodySchema>;

export function parseApiErrorBody(value: unknown): ApiErrorBody {
  const parsed = apiErrorBodySchema.safeParse(value);
  return parsed.success ? parsed.data : {};
}

// True for the error of a cancelled request. It reads the name and not the class, because a `DOMException` can
// come from another realm, where `instanceof` is false.
export function isAbortError(error: unknown): boolean {
  return (
    typeof error === 'object' && error !== null && 'name' in error && error.name === 'AbortError'
  );
}

// What went wrong: `network` (no complete response arrived), `http` (the API answered with a failure status) or
// `invalid-response` (the API answered 2xx with a body that is not what the caller expects).
export type ApiErrorKind = 'network' | 'http' | 'invalid-response';

// The error every failed API call throws. A cancelled call is not a failure and throws the abort itself.
// `status` is the HTTP status, or 0 for a `network` error.
export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status: number;
  // What the API sent with a failure. `body.message` is for logs: no code builds UI text from it.
  readonly body: ApiErrorBody;

  constructor(
    kind: ApiErrorKind,
    message: string,
    options: { status: number; body?: ApiErrorBody; cause?: unknown },
  ) {
    super(message, { cause: options.cause });
    this.name = 'ApiError';
    this.kind = kind;
    this.status = options.status;
    this.body = options.body ?? {};
  }
}

// The sentence a screen shows for a failed call. The API's own `message` is never shown.
export function describeApiError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.kind === 'network') {
      return 'The server could not be reached. Check your connection and try again.';
    }
    if (error.status === 429) {
      return 'Too many requests. Wait a moment and try again.';
    }
  }
  return 'Something went wrong. Please try again.';
}
