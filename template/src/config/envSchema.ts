import * as z from 'zod';

const httpUrl = z.url({ protocol: /^https?$/ });

const envSchema = z.object({
  // The backend API. No default: a missing value fails with its name.
  VITE_API_BASE_URL: httpUrl.transform((value) => value.replace(/\/+$/, '')),
  VITE_APP_ENVIRONMENT: z.enum(['local', 'staging', 'production']),
});

export type AppEnv = {
  apiBaseUrl: string;
  appEnvironment: 'local' | 'staging' | 'production';
  // The one production flag: the robots meta tag and robots.txt read it (VUI-051).
  isProductionSite: boolean;
};

// An empty variable counts as missing, so `KEY=` in a .env file falls back like an absent one.
function present(value: unknown): string | undefined {
  return typeof value === 'string' && value.trim() !== '' ? value.trim() : undefined;
}

// Reads the VITE_* variables of one source. `env.ts` passes `import.meta.env`, and `vite.config.ts` passes
// what `loadEnv` read, so the app and the build judge the same values by the same schema.
export function parseEnv(source: Record<string, unknown>): AppEnv {
  const parsed = envSchema.safeParse({
    VITE_API_BASE_URL: present(source['VITE_API_BASE_URL']),
    VITE_APP_ENVIRONMENT: present(source['VITE_APP_ENVIRONMENT']) ?? 'local',
  });
  if (!parsed.success) {
    const problems = parsed.error.issues
      .map((issue) => `${String(issue.path[0])}: ${issue.message}`)
      .join('; ');
    throw new Error(`Invalid environment. Copy .env.example to .env and fix: ${problems}`);
  }
  return {
    apiBaseUrl: parsed.data.VITE_API_BASE_URL,
    appEnvironment: parsed.data.VITE_APP_ENVIRONMENT,
    isProductionSite: parsed.data.VITE_APP_ENVIRONMENT === 'production',
  };
}
