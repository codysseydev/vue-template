import * as z from 'zod';

// The report of the Health slice of the backend, `StatusResource` in the Laravel and Symfony packs.
const healthStatusSchema = z.object({
  app: z.string(),
  environment: z.string(),
  database_reachable: z.boolean(),
});

// The API wraps the report in `data`. The service unwraps it.
export const healthResponseSchema = z.object({ data: healthStatusSchema });

export type HealthStatus = z.infer<typeof healthStatusSchema>;
