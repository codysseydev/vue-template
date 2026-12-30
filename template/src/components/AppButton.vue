<script setup lang="ts">
type Props = {
  variant?: 'primary' | 'secondary';
  type?: 'button' | 'submit' | 'reset';
  disabled?: boolean;
};

const { variant = 'primary', type = 'button', disabled = false } = defineProps<Props>();
const emit = defineEmits<{ click: [event: MouseEvent] }>();
</script>

<template>
  <button
    :type="type"
    :disabled="disabled"
    class="inline-flex min-h-10 items-center justify-center rounded-control border px-4 py-2 font-semibold disabled:cursor-not-allowed disabled:opacity-60"
    :class="
      variant === 'primary'
        ? 'border-accent bg-accent text-on-accent hover:bg-accent-hover'
        : 'border-subtle bg-surface text-strong hover:bg-surface-raised'
    "
    @click="emit('click', $event)"
  >
    <slot />
  </button>
</template>
