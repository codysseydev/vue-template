import { useQuery } from '@tanstack/vue-query';

import { fetchHealth } from './healthService';

// Server data lives in the query cache. The Pinia store of this feature holds view state only.
export function useHealthQuery() {
  return useQuery({
    queryKey: ['health', 'status'],
    queryFn: ({ signal }) => fetchHealth(signal),
  });
}
