import type { HealthStatus } from './healthSchema';

// The API is up when it answered, so the report is healthy when its database is reachable too.
export function isHealthy(health: HealthStatus): boolean {
  return health.database_reachable;
}

// One sentence for the report.
export function describeHealth(health: HealthStatus): string {
  const database = isHealthy(health) ? 'reachable' : 'unreachable';
  return `${health.app} on ${health.environment}: database ${database}`;
}
