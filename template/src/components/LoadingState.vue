<script setup lang="ts">
type Props = {
  // Names what is loading, for example "Loading API health".
  label: string;
};

defineProps<Props>();
</script>

<template>
  <!-- One status region announces the whole loading state; the bones stay hidden (VUI-036). -->
  <div role="status" :aria-label="label" class="flex flex-col gap-3">
    <div aria-hidden="true" class="h-5 w-3/4 animate-pulse rounded-control bg-skeleton"></div>
    <div aria-hidden="true" class="h-5 w-1/2 animate-pulse rounded-control bg-skeleton"></div>
  </div>
</template>
