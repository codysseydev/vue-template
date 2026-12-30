# {{PRODUCT_NAME}} agent guide

{{PRODUCT_PITCH}}

Vue 3 single-page frontend of a separate API with its own cookie auth: Vue Router, Pinia, TanStack Query, Tailwind 4, Vitest. There is no server code. The layout is in `docs/ARCHITECTURE.md`.

## Rules

The rules are the Kanon skills in `.claude/skills/`. The Vue rule files (`vue-kanon/references/vue-*.md`) hold no active rule yet. Until they do, these apply:

- the core rules in `core-kanon/references/core.md`,
- the TypeScript rules in `typescript-kanon/references/`,
- the guard test, `test/architectureRules.test.ts`.

Read `vue-kanon/SKILL.md` for the stack and the premise (Composition API with `<script setup lang="ts">` only). `kanon-pr-audit` checks a branch against the active rules and reads its mode from `.ai/kanon.yml`.

The skill folders are copies. Do not edit them here.

`test/architectureRules.test.ts` holds the guard rows of `vue-kanon`. An exception is an allowlist entry with a reason beside the row. The pattern of a row stays as it is.

Lint and format settings: `docs/TOOLING.md`. The comment above each lint rule names the Kanon rule it checks.

## Commands

`.factory/recipe.yml` is the gate source: `pnpm install`, `pnpm typecheck`, `pnpm check` (lint, format check and knip), `pnpm test`, `pnpm build`, `pnpm e2e`. Run `pnpm exec playwright install --only-shell chromium` once before `pnpm e2e`.

`pnpm typecheck` runs `vue-tsc` from `tools/vue-tsc/` on TypeScript 6.0.3, because `vue-tsc` does not run on the TypeScript 7 of the app. Both versions are exact and move by hand: see "Updating the pins" in `README.md`. Never add a pnpm `overrides` entry for them.

In a product on Vite+ (the scripts in `package.json` call `vp`), tests import from `vite-plus/test`, not from `vitest`.

## Add a feature

1. Create `src/features/<name>/` with the page component, the service, the query composable and the tests beside them. A component that only this feature uses sits in its `components/` folder.
2. Add every API path to `src/api/routes.ts`. Only a service imports `apiClient`.
3. Add the route to `src/router/index.ts` with a lazy `import()` and a `meta.title`.
4. A form uses TanStack Form with a Zod schema: see "Forms" in `docs/ARCHITECTURE.md`.

Never use em dashes in code comments, docs or commit messages.
