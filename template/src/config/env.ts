import { parseEnv } from './envSchema';

// The only reader of `import.meta.env` in src/ (the one environment module).
export const env = parseEnv(import.meta.env);
