# Lint and format

`.oxlintrc.json` is written by hand until the Kanon can generate it (codysseydev/codyssey-skills#400). The comment above each rule names the Kanon rule it checks. Oxlint reads the `<script>` blocks of `.vue` files and the type-aware rules run on `.ts` files only, so keep logic that needs them in `.ts` files. It reads no template: the template rules are rows of the guard test or are left to review.

`.oxfmtrc.json` sets `printWidth` 100, `singleQuote` and Tailwind class sorting. Lint, format and knip skip `.claude/skills/` and `pnpm-lock.yaml`.

`pnpm check` runs `oxlint`, `oxfmt --check` and `knip`. `pnpm lint` runs Oxlint alone and `pnpm format` writes the formatted layout.
