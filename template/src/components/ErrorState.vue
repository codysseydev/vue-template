<script setup lang="ts">
type Props = {
  // Defaults to a generic sentence, so a caller with nothing to add passes nothing.
  message?: string;
};

const { message = 'Something went wrong. Please try again.' } = defineProps<Props>();
</script>

<template>
  <!-- The root is the alert, so a caller adds no other alert around it (VUI-025). -->
  <div
    role="alert"
    class="flex flex-col gap-3 rounded-surface border border-danger bg-danger-surface p-4"
  >
    <p class="wrap-break-word text-danger">{{ message }}</p>
    <slot />
  </div>
</template>
