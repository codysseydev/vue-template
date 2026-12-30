<script setup lang="ts">
import type { HealthStatus } from '../healthSchema';

type Props = {
  id: string;
  health: HealthStatus;
};

defineProps<Props>();
</script>

<template>
  <dl :id="id" class="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-body">
    <dt class="text-muted">App</dt>
    <dd class="wrap-break-word">{{ health.app }}</dd>
    <dt class="text-muted">Environment</dt>
    <dd class="wrap-break-word">{{ health.environment }}</dd>
    <dt class="text-muted">Database</dt>
    <dd>{{ health.database_reachable ? 'Reachable' : 'Unreachable' }}</dd>
  </dl>
</template>
