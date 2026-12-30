// Every path of the backend API. Nothing else in src/ spells out an API path. A path with a value is a
// function that encodes it.
export const API_ROUTES = {
  // The Laravel pack (Sanctum) and the Symfony pack both serve the health report here.
  health: { status: '/api/health/status' },
  // Sanctum's CSRF cookie request, sent once after a CSRF failure.
  csrfCookie: '/sanctum/csrf-cookie',
} as const;
