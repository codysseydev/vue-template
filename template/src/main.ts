import { VueQueryPlugin } from '@tanstack/vue-query';
import { createPinia } from 'pinia';
import { createApp } from 'vue';

import App from './App.vue';
import { createQueryClient } from './api/queryClient';
import './config/env';
import { createAppRouter } from './router';
import './styles.css';

// Importing the env module first makes a missing or wrong variable fail here, with its name.
createApp(App)
  .use(createPinia())
  .use(VueQueryPlugin, { queryClient: createQueryClient() })
  .use(createAppRouter())
  .mount('#app');
