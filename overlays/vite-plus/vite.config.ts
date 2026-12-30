import tailwindcss from '@tailwindcss/vite';
import vue from '@vitejs/plugin-vue';
import { defineConfig, lazyPlugins } from 'vite-plus';

// The config runs as native Node ESM, so its imports carry the file extension and the JSON import its type.
import product from './src/config/product.json' with { type: 'json' };
import { siteHead } from './vite/siteHead.ts';

export default defineConfig({
  // The hook in .vite-hooks/pre-commit runs this. Oxlint fixes what it can and fails on the rest.
  staged: { '*': 'vp check --fix --deny-warnings' },
  // Written by hand until the Kanon can generate it (codysseydev/codyssey-skills#400).
  fmt: {
    printWidth: 100,
    singleQuote: true,
    sortTailwindcss: { stylesheet: './src/styles.css' },
    ignorePatterns: ['pnpm-lock.yaml', '.claude/skills'],
  },
  // Written by hand until the Kanon can generate it (codysseydev/codyssey-skills#400).
  // The comment above a rule names the Kanon rule it checks.
  lint: {
    // VTOOL-007: the vue plugin, and every other plugin the project uses.
    plugins: ['typescript', 'vue', 'vitest', 'import', 'unicorn'],
    categories: { correctness: 'error' },
    options: {
      // VTOOL-007: type-aware rules run on the .ts files (Vite+ brings oxlint-tsgolint).
      typeAware: true,
      // VTOOL-014: `vp check` does not typecheck .vue files, and typeCheck: true reports TS2307 for every
      // import of one. vue-tsc stays its own step: `pnpm typecheck`.
      typeCheck: false,
      // TSTOOL-002: clean output, and no unused disable directive.
      denyWarnings: true,
      reportUnusedDisableDirectives: 'error',
    },
    ignorePatterns: [
      // Anchored: a product module may be called Coverage or Dist.
      '/dist/',
      '/dist-e2e/',
      '/coverage/',
      '/test-results/',
      '/playwright-report/',
      '.claude/skills',
    ],
    rules: {
      // VSFC-011
      'vue/no-import-compiler-macros': 'error',
      // VSFC-012
      'vue/no-export-in-script-setup': 'error',
      // VSFC-013
      'vue/no-expose-after-await': 'error',
      // VSFC-014
      'vue/valid-define-options': 'error',
      // VSFC-015
      'vue/define-props-declaration': ['error', 'type-based'],
      // VSFC-016
      'vue/valid-define-props': 'error',
      'vue/valid-define-emits': 'error',
      // VSFC-017
      'vue/prop-name-casing': 'error',
      // VSFC-018
      'vue/no-required-prop-with-default': 'error',
      // VSFC-019
      'vue/no-reserved-props': 'error',
      // VSFC-006
      'vue/no-reserved-component-names': [
        'error',
        { disallowVueBuiltInComponents: true, disallowVue3BuiltInComponents: true },
      ],
      // VSFC-022
      'vue/define-emits-declaration': ['error', 'type-based'],
      // VSFC-001: defineComponent is not used. The default-export half is in the overrides below.
      'no-restricted-imports': [
        'error',
        { paths: [{ name: 'vue', importNames: ['defineComponent'] }] },
      ],
      // TS-002
      'typescript/no-explicit-any': 'error',
      // TS-005
      'typescript/consistent-type-definitions': ['error', 'type'],
      // TS-007
      'typescript/no-unsafe-type-assertion': 'error',
      // TSTOOL-011
      'typescript/consistent-type-imports': 'error',
      // TSTOOL-012
      'typescript/no-unnecessary-condition': 'error',
      // TSTEST-001
      'vitest/expect-expect': 'error',
      'vitest/no-restricted-matchers': [
        'error',
        {
          toBeDefined: 'Assert the exact value.',
          toBeTruthy: 'Assert the exact value.',
          toBeFalsy: 'Assert the exact value.',
        },
      ],
      // TSTEST-002
      'typescript/unbound-method': 'error',
      // TSDESIGN-002
      'unicorn/no-array-sort': ['error', { allowExpressionStatement: false }],
      'unicorn/no-array-reverse': ['error', { allowExpressionStatement: false }],
      // VTOOL-007, VTOOL-008: a promise that nobody awaits is reported in the .ts files
      'typescript/no-floating-promises': ['error', { ignoreVoid: false }],
      'typescript/no-misused-promises': 'error',
    },
    overrides: [
      {
        // The guard rows are copied from the Kanon unchanged (TSTEST-004). Its `.sort()` orders a fresh list.
        files: ['test/architectureRules.test.ts'],
        rules: { 'unicorn/no-array-sort': 'off' },
      },
      {
        // VSFC-001: a component is written in <script setup>, so a .vue file has no default export.
        files: ['**/*.vue'],
        rules: { 'import/no-default-export': 'error' },
      },
    ],
  },
  plugins: lazyPlugins(() => [vue(), tailwindcss(), siteHead(product)]),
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
