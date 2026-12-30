<script setup lang="ts">
import type { HealthStatus } from '../healthSchema';
import { describeHealth } from '../healthText';

type Props = {
  health: HealthStatus;
};

defineProps<Props>();
</script>

<template>
  <p class="wrap-break-word text-body">{{ describeHealth(health) }}</p>
</template>
