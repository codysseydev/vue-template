import { apiClient } from '../../api/client';
import { API_ROUTES } from '../../api/routes';

import { healthResponseSchema } from './healthSchema';
import type { HealthStatus } from './healthSchema';

export async function fetchHealth(signal?: AbortSignal): Promise<HealthStatus> {
  const response = await apiClient.get(API_ROUTES.health.status, healthResponseSchema, { signal });
  return response.data;
}
