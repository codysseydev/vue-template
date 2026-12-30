<script setup lang="ts">
import { RouterLink, RouterView } from 'vue-router';

import product from './config/product.json';
</script>

<template>
  <div class="mx-auto flex min-h-dvh w-full max-w-3xl flex-col px-4">
    <a href="#main" class="skip-link">Skip to the content</a>
    <header class="border-b border-subtle py-2">
      <RouterLink :to="{ name: 'home' }" class="inline-flex min-h-10 items-center font-semibold">
        {{ product.name }}
      </RouterLink>
    </header>
    <!-- The one <main> of the app: a page never renders another (VUI-015). -->
    <main id="main" tabindex="-1" class="flex-1 py-8">
      <RouterView />
    </main>
  </div>
</template>
