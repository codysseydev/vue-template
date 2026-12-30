# {{PRODUCT_NAME}} frontend

{{PRODUCT_PITCH}}

This is the frontend of {{PRODUCT_NAME}}: a Vue 3 single-page app. The backend API owns the data and the cookie auth session. This repo holds the pages, the UI and the calls to the API.

## Requirements

Install both yourself. This project does not use Corepack, which Node 26 does not ship.

- Node 26 (https://nodejs.org/en/download). `.nvmrc` holds the major, and `package.json` stops the install on another one.
- pnpm 12, from the pnpm installer or `npm install -g pnpm`. `packageManager` in `package.json` names the exact version, and pnpm switches to it.

## Setup

```bash
cp .env.example .env     # then set the API URL
pnpm install
pnpm dev                 # http://localhost:3000
```

The dev server uses port 3000 and fails when it is taken, because the backend templates allow the origin `http://localhost:3000` for cookie calls.

`.env.example` lists every variable. Vite ships each `VITE_` variable to the browser, so no secret goes in one. Add a new variable there and to `src/config/envSchema.ts`, never to a committed `.env`. A build stops when `VITE_API_BASE_URL` is missing or is not an http or https URL.

Only a build with `VITE_APP_ENVIRONMENT=production` lets crawlers in. Every other build, and the dev server, puts a `noindex, nofollow` robots meta tag on the page, and such a build writes a `robots.txt` that disallows everything.

## Checks

```bash
pnpm typecheck   # vue-tsc from tools/vue-tsc, on every .ts and .vue file
pnpm check       # lint, format check and knip
pnpm test        # Vitest and Vue Test Utils, the guard test included
pnpm build       # production build, needs VITE_API_BASE_URL
pnpm e2e         # Playwright against a production build and a stubbed API
pnpm format      # writes the formatted layout
```

Before the first `pnpm e2e`, install the browser: `pnpm exec playwright install --only-shell chromium`. The end-to-end tests build the app into `dist-e2e/`, serve it on `127.0.0.1:3100` and answer every API call from the test itself, on a host that cannot resolve.

`.factory/recipe.yml` lists the checks every change must pass. `.github/workflows/` runs the same checks on pull requests to `main`, and `static.yml` also runs `pnpm audit --prod --audit-level=high`. A newly published advisory can therefore fail a pull request that did not change the dependency.

## Where things live

- Rules: the Kanon skills in `.claude/skills/`. `AGENTS.md` says which apply today.
- Layout and the flow from page to API: `docs/ARCHITECTURE.md`.
- Lint and format settings: `docs/TOOLING.md`.
- Forms with TanStack Form, Zod and server-side errors: the "Forms" section of `docs/ARCHITECTURE.md`. No form ships with the template, and knip ignores `@tanstack/vue-form` for that reason.
- API paths: every path is a constant in `src/api/routes.ts`.
- Product name and pitch: `src/config/product.json`. The document title and description are built from it at build time.
- Decisions: `docs/decisions/`.

## Two TypeScript versions

The app lists `typescript` 7.1.2, for the tools that read its `tsconfig.json`, such as knip and the editor (VTOOL-003). `vue-tsc` does not run on TypeScript 7 (it stops with `ERR_PACKAGE_PATH_NOT_EXPORTED`), so `.vue` files are checked by `vue-tsc` 3.4.5 on TypeScript 6.0.3 in a separate package, `tools/vue-tsc/`. It is a member of the pnpm workspace and has its own `package.json`. Both versions there are exact.

`pnpm typecheck` runs `vue-tsc` from that package against the `tsconfig.json` of the app. The config includes every `.ts` and `.vue` file, the tests, `e2e/` and the config files, and sets `noUnusedLocals` and `noUnusedParameters`.

Two things keep the version in `tools/vue-tsc/` at 6.0.3:

- The package is isolated, so `pnpm add` and `pnpm remove` at the root do not change it. Check with `node -p "require('typescript/package.json').version"` in `tools/vue-tsc/`: it prints `6.0.3`.
- There is no pnpm `overrides` entry for `vue-tsc>typescript`, because it pointed back at TypeScript 7 after later installs. Do not add one, and do not add `declare module '*.vue'`.

## Updating the pins

`typescript` and `vue-tsc` are exact, and nothing moves them by itself: `update.ignoreDeps` in `pnpm-workspace.yaml` makes `pnpm update` skip them, and `.github/dependabot.yml` ignores them. Move them by hand:

1. Pick a `vue-tsc` version, and the newest TypeScript 6 it supports (`npm view typescript@6 version`).
2. Write both versions in `tools/vue-tsc/package.json`, exact, without `^` or `~`.
3. Run `pnpm install`, then `node -p "require('typescript/package.json').version"` in `tools/vue-tsc/`. It must print the version you wrote.
4. Run `pnpm typecheck`. Plant a type error in a component script, one in a template and an unused local, and check that each fails.
5. For the app's `typescript`, edit the exact version in `package.json`, run `pnpm install` and `pnpm check`.
6. Commit `pnpm-lock.yaml` with the change.

Every other package has a caret range, and the lockfile is committed. Dependabot moves them weekly in groups. A Vite+ product has two exceptions, see "Vite+ products".

## Lint and format

Lint and format settings, and what the linter does not see, are in `docs/TOOLING.md`.

## Vite+ products

This section applies when the scripts in `package.json` call `vp`. Otherwise skip it.

- Unit tests and the guard test import from `vite-plus/test`, not from `vitest`.
- A pre-commit hook, `.vite-hooks/pre-commit`, runs `vp check --fix --deny-warnings` on the staged files. `pnpm install` sets it up.
- `vite` and `vite-plus` move by hand, together: Dependabot ignores them. Their versions are under `catalog` in `pnpm-workspace.yaml`. See "The pinned tool versions" in `docs/TOOLING.md`.

## The guard test

`test/architectureRules.test.ts` holds one row for each template and config rule of the Kanon that Oxlint cannot check: `v-html`, `v-for` keys, `v-if` with `v-for`, one-word component names, the pin of `vue-tsc`, the pin of pnpm, `alt` on images and click listeners on `div` and `span`. A row is a pattern, an allowlist, a rule id and a fix line over one shared helper. The failure message names the row and the fix. The id `VSEC-xxx-v-html` is a placeholder: the Kanon has no Vue security rule yet.

The file is a copy of the `ts` blocks of `vue-kanon/references/guard-rows.md`, with `SOURCE`, `importOf`, `moduleOf` and `posix` removed because no row uses them. The pattern of a row stays as it is. To allow an exception, add an entry to the `allowlist` of the row:

```ts
allowlist: [{ key: 'src/components/LegacyHelp.vue', reason: 'why this file may do it' }],
```

The key is the file path and matches exactly. An entry with no reason fails, and so does an entry that no longer matches a violation, so delete it when the file is fixed. A `v-html` fails until its value is one call of a function listed in `SANITIZERS`. That list is part of the rule, and it starts empty.

## Health sample page

The sample page at `/health` shows the report of `GET /api/health/status`: loading, error with a retry, and the result. It is the template's proof that the frontend reaches the backend. Until a backend serves `/api/health/status` at `VITE_API_BASE_URL`, the page shows the error state. `/` redirects to it. A product replaces the redirect with its home page.

Generated on {{DATE}}.
