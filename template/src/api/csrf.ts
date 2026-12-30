// The CSRF names of the backend. These are the Laravel Sanctum names: the API sets the cookie, the client
// copies its value into the header, and a CSRF failure answers 419.
export const CSRF_COOKIE_NAME = 'XSRF-TOKEN';
export const CSRF_HEADER_NAME = 'X-XSRF-TOKEN';
export const CSRF_FAILURE_STATUS = 419;

// Reads one cookie of the current page by name. Returns null when the cookie is absent or cannot be decoded.
export function getCookie(name: string): string | null {
  for (const pair of document.cookie.split('; ')) {
    const separator = pair.indexOf('=');
    if (separator > 0 && pair.slice(0, separator) === name) {
      try {
        return decodeURIComponent(pair.slice(separator + 1));
      } catch {
        // Safe to ignore: a malformed value is no token, and the API answers a write without one with a 419.
        return null;
      }
    }
  }
  return null;
}
