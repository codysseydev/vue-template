import { defineConfig, devices } from '@playwright/test';

const siteUrl = 'http://127.0.0.1:3100';

export default defineConfig({
  testDir: './e2e',
  testMatch: '**/*.spec.ts',
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  reporter: 'list',
  use: { baseURL: siteUrl },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: {
    // Builds into its own folder, so the fake API URL below never lands in dist/. Port 3100 stays clear of the
    // dev server (3000) and of the usual API port (8000). The API itself is stubbed in each test.
    command:
      'pnpm exec vite build --outDir dist-e2e --emptyOutDir && pnpm exec vite preview --outDir dist-e2e --host 127.0.0.1 --port 3100 --strictPort',
    url: siteUrl,
    // A server left over from another run would serve another build.
    reuseExistingServer: false,
    timeout: 120_000,
    // The .invalid top-level domain never resolves, so a request that is not stubbed cannot reach a real server.
    env: { VITE_API_BASE_URL: 'http://api.example.invalid', VITE_APP_ENVIRONMENT: 'local' },
  },
});
