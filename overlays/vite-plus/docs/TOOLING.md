# Lint and format

This repository runs on Vite+ (`vp`). `vp` runs Vite, Vitest, Oxlint and Oxfmt behind one command, and the scripts in `package.json` call it: `pnpm dev`, `pnpm build`, `pnpm test`, `pnpm lint`, `pnpm format` and `pnpm check`.

The settings are in `vite.config.ts` and nowhere else (VTOOL-009, VTOOL-010):

- the `lint` block holds what a plain project keeps in `.oxlintrc.json`. It is written by hand until the Kanon can generate it (codysseydev/codyssey-skills#400). The comment above each rule names the Kanon rule it checks. Do not add an `.oxlintrc.json`: Vite+ does not read it when the block exists.
- the `fmt` block holds what a plain project keeps in `.oxfmtrc.json`: `printWidth` 100, `singleQuote` and Tailwind class sorting.
- the `staged` block is what the pre-commit hook runs on the staged files.

`pnpm check` runs `vp check --deny-warnings` (lint and format check) and then `knip`. Lint, format and knip skip `.claude/skills/` and `pnpm-lock.yaml`.

## `vp check` does not typecheck `.vue` files

`typeAware` is `true` and `typeCheck` is `false` in the `lint` block (VTOOL-014). `typeAware` runs the type-aware rules on the `.ts` files, so keep logic that needs them in `.ts` files. `typeCheck: true` makes `vp check` report TS2307 for every import of a `.vue` file, and `vp migrate` hides that with a `declare module '*.vue'` shim, which VTOOL-005 forbids and which lets a wrong prop type pass. `.vue` files are checked by `pnpm typecheck` only. Do not add the shim.

## Tests import from `vite-plus/test`

A test file imports `describe`, `expect`, `it` and `vi` from `'vite-plus/test'`, not from `'vitest'`. The `vitest` package is not a dependency, and Vite+ ships its own copy of Vitest. The config imports `defineConfig` from `'vite-plus'`.

## The pre-commit hook

`.vite-hooks/pre-commit` runs `vp staged`, which runs `vp check --fix --deny-warnings` on the staged files. A commit with a lint error is refused. The `prepare` script runs `vp config`, which points `core.hooksPath` of the nearest Git repository at `.vite-hooks/_`. Run `pnpm install` only inside this repository.

## The pinned tool versions

`vite-plus` pins its own Oxlint, Oxfmt and Vitest, so a version in `package.json` cannot move them. `catalog` and `overrides` in `pnpm-workspace.yaml` are written by `vp migrate` and stay as they are. Change them together by hand: see "Vite+" in the README of the vue-template repository.
