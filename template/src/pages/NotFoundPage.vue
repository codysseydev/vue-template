<script setup lang="ts">
import { RouterLink } from 'vue-router';
</script>

<template>
  <section aria-labelledby="not-found-heading" class="flex flex-col gap-4">
    <h1 id="not-found-heading">Page not found</h1>
    <p class="text-body">There is nothing at this address.</p>
    <p>
      <RouterLink :to="{ name: 'home' }" class="inline-flex min-h-10 items-center">
        Go to the start page
      </RouterLink>
    </p>
  </section>
</template>
