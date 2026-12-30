import tailwindcss from '@tailwindcss/vite';
import vue from '@vitejs/plugin-vue';
import { defineConfig } from 'vitest/config';

// The config runs as native Node ESM, so its imports carry the file extension and the JSON import its type.
import product from './src/config/product.json' with { type: 'json' };
import { siteHead } from './vite/siteHead.ts';

export default defineConfig({
  plugins: [vue(), tailwindcss(), siteHead(product)],
  // The backend templates allow the origin http://localhost:3000 for cookie calls.
  server: { port: 3000, strictPort: true },
  test: {
    environment: 'jsdom',
    include: ['src/**/*.test.ts', 'test/**/*.test.ts', 'vite/**/*.test.ts'],
    // A clean clone has no .env file.
    env: { VITE_API_BASE_URL: 'http://api.test', VITE_APP_ENVIRONMENT: 'local' },
    restoreMocks: true,
    unstubGlobals: true,
  },
});
