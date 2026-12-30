import { describe, expect, it } from 'vitest';

import { parseEnv } from './envSchema';

describe('parseEnv', () => {
  it('reads the API URL and drops trailing slashes', () => {
    const env = parseEnv({ VITE_API_BASE_URL: 'https://api.example.test//' });

    expect(env.apiBaseUrl).toBe('https://api.example.test');
  });

  it('defaults the environment to local, which is not the production site', () => {
    const env = parseEnv({ VITE_API_BASE_URL: 'http://localhost:8000' });

    expect(env).toEqual({
      apiBaseUrl: 'http://localhost:8000',
      appEnvironment: 'local',
      isProductionSite: false,
    });
  });

  it('treats an empty variable as missing', () => {
    const env = parseEnv({ VITE_API_BASE_URL: 'http://localhost:8000', VITE_APP_ENVIRONMENT: ' ' });

    expect(env.appEnvironment).toBe('local');
  });

  it('marks only the production environment as the production site', () => {
    const base = { VITE_API_BASE_URL: 'https://api.example.test' };

    expect(parseEnv({ ...base, VITE_APP_ENVIRONMENT: 'production' }).isProductionSite).toBe(true);
    expect(parseEnv({ ...base, VITE_APP_ENVIRONMENT: 'staging' }).isProductionSite).toBe(false);
  });

  it('fails with the name of a missing API URL', () => {
    expect(() => parseEnv({})).toThrow(/VITE_API_BASE_URL/);
  });

  it.each(['localhost:8000', 'ftp://api.example.test', 'not a url'])(
    'rejects the API URL %s',
    (value) => {
      expect(() => parseEnv({ VITE_API_BASE_URL: value })).toThrow(/VITE_API_BASE_URL/);
    },
  );

  it('rejects an unknown environment', () => {
    expect(() =>
      parseEnv({ VITE_API_BASE_URL: 'http://localhost:8000', VITE_APP_ENVIRONMENT: 'prod' }),
    ).toThrow(/VITE_APP_ENVIRONMENT/);
  });
});
