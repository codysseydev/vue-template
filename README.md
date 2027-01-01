# vue-template

A template for the frontend of a product: a single-page app in Vue 3 and TypeScript that talks to a separate API. `template/` is a tokenized app and `scripts/new-repo.py` fills in a product name, a slug and the features. The app follows the rules of `vue-kanon` in [codysseydev/codyssey-skills](https://github.com/codysseydev/codyssey-skills).

## The app

- A single-page app on Vue Router. There is no server code.
- The frontend of a separate API with its own cookie auth. Every API path is in one folder, `src/api/`.
- One sample feature, `src/features/health/`, reads the health endpoint of the backend through that client.
- Every component is `<script setup lang="ts">`. There is no Options API and no `defineComponent`.
- The guard test, `test/architectureRules.test.ts`, runs every guard row of `vue-kanon` with empty allowlists.

## Stack

Versions are in `template/package.json`.

| Area           | Choice                                                                                  |
| -------------- | --------------------------------------------------------------------------------------- |
| Runtime        | Node 26, pnpm 12                                                                        |
| Framework      | Vue 3.5, Vue Router, Pinia                                                              |
| Styling        | Tailwind CSS 4                                                                          |
| Server data    | TanStack Query                                                                          |
| Forms          | TanStack Form, Zod                                                                      |
| Build and test | Vite, Vitest, Vue Test Utils                                                            |
| Language       | TypeScript. `vue-tsc` on TypeScript 6.0.3 (`tools/vue-tsc/`) checks every `.ts` and `.vue` file. TypeScript 7 at the app root serves tools that read the tsconfig, such as knip and the editor |
| Lint, format   | Oxlint, Oxfmt                                                                           |

Vite+ (`vp`) is optional and is applied with `--vite-plus`, see "Vite+".

## Requirements

- To make a repository: Python 3.9 or newer, standard library only, and Git 2.28 or newer with `user.name` and `user.email` set.
- To work in the repository it makes: Node 26 and pnpm. You do not install pnpm 12 yourself: the `packageManager` field of `package.json` makes pnpm switch to that version. Its own `README.md` has the setup.

## Make a repository

```
git clone https://github.com/codysseydev/vue-template.git
cd vue-template
python3 scripts/new-repo.py --name "Sample Product" --slug sample-product \
    --pitch "One line." --target ../sample-product --modules Orders,SessionPacks
```

The target must be missing or empty, and outside `template/`, `module-template/` and `overlays/`. The script fills the tokens, refuses to finish when a token is left, runs `git init` and makes the first commit. Exit code 2 means bad input or a leftover token, and 1 means a git command failed. A run that fails removes what it wrote. Then follow the `README.md` of the new repository.

| Flag          | Meaning                                                                                                                                       |
| ------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| `--name`      | Product name. One line of plain text, no quote, dollar sign or ampersand. Markdown characters such as `*` and `_` are refused, because the formatter would rewrite them |
| `--slug`      | Lowercase letters, digits and single hyphens, at most 50 characters. The package is named `<slug>-frontend`                                    |
| `--pitch`     | One line of plain text. The limits of the name about Markdown apply                                                                            |
| `--target`    | Directory to create                                                                                                                            |
| `--modules`   | Comma-separated names in StudlyCase only: `Clients,SessionPacks`. A lowercase or kebab-case name exits 2. Each name gets `src/features/<kebab-case>/` from `module-template/`. Refused after kebab-casing: `health` (the sample feature), every folder directly under `template/src/`, and `api`, `app`, `assets`, `components`, `composables`, `config`, `constants`, `features`, `lib`, `router`, `stores`, `styles`, `test`, `tests`, `types`, `utils`, `views` |
| `--date`      | `YYYY-MM-DD`, default today                                                                                                                    |
| `--vite-plus` | A product on Vite+: applies `overlays/vite-plus/` over the product and rewrites the test imports, see "Vite+". Exits 2 when the folder is missing    |
| `--no-git`    | Skip `git init` and the first commit                                                                                                           |

Tokens: `{{PRODUCT_NAME}}`, `{{PRODUCT_SLUG}}`, `{{PRODUCT_PITCH}}` and `{{DATE}}`, and in `module-template/` also `{{MODULE}}` (kebab-case) and `{{MODULE_PASCAL}}`. They may stand in file names. Values in `.json` and `.jsonc` files are JSON-escaped. Keep the name and the pitch out of `.ts`, `.vue`, `.html` and `.css` files: a quote or a long line breaks a check. Files under `.claude/skills/` are copied byte for byte, with no token replaced, and the leftover-token scan skips them.

## Vite+

`--vite-plus` makes a product that runs on [Vite+](https://viteplus.dev) (`vp`), which runs Vite, Vitest, Oxlint and Oxfmt behind one command (VTOOL-014). The scripts keep their names (`pnpm check`, `pnpm test`, `pnpm build`, ...), so `.factory/recipe.yml`, the workflows and the guard test are the same as in the plain product.

The script applies `overlays/vite-plus/` after `template/` and before the modules. Then every `.ts` file outside `.claude/` has the import source `'vitest'` changed to `'vite-plus/test'`. Only the exact specifier changes: `'vitest/config'` does not. The overlay holds only the files that differ:

| File                          | What changes                                                                                                                                  |
| ----------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| `.oxlintrc.json`, `.oxfmtrc.json` | Deleted. The settings are in the `lint` and `fmt` blocks of `vite.config.ts` (VTOOL-009, VTOOL-010). Vite+ ignores an `.oxlintrc.json` next to a `lint` block |
| `vite.config.ts`              | `defineConfig` from `vite-plus`, the `lint`, `fmt` and `staged` blocks, `lazyPlugins`. The rules, overrides and rule-id comments are those of `.oxlintrc.json`. `typeAware` is `true` and `typeCheck` is `false` |
| `package.json`                | `vp` in the scripts and a `prepare` script (`vp config`). `oxlint`, `oxfmt`, `oxlint-tsgolint` and `vitest` are gone, `vite-plus` is added and `vite` comes from the catalog |
| `pnpm-workspace.yaml`         | Adds the `catalog` and `overrides` that `vp migrate` writes                                                                                   |
| `pnpm-lock.yaml`              | The second lockfile of this repository                                                                                                        |
| `.vite-hooks/pre-commit`      | `vp staged`: `vp check --fix --deny-warnings` on the staged files                                                                              |
| `playwright.config.ts`        | `vp build` and `vp preview` in place of `vite build` and `vite preview`, because `vite` is not a binary of the product                       |
| `.github/dependabot.yml`      | Ignores `vite` and `vite-plus`, which move by hand, and has no `oxc` or `vite` group                                                          |
| `docs/TOOLING.md`             | The lint and format notes for Vite+                                                                                                           |

`overlays/vite-plus/overlay.json` is `{ "delete": ["path/in/the/product", ...] }`, the files of the product to remove. A listed file that the product does not have exits 2. The overlay's root `README.md` describes the overlay and is not copied. Every other file is copied over the product with the same token handling as `template/`. `tests/test_overlay_drift.py` fails when the overlay and `template/` differ in anything but a listed key, rule or file.

`vp check` does not typecheck `.vue` files, so `pnpm typecheck` (`vue-tsc` in `tools/vue-tsc/`) stays its own step. Do not set `typeCheck` to `true` and do not add `declare module '*.vue'`: see VTOOL-014 and `overlays/vite-plus/README.md`.

`pnpm install` runs `vp config`, which sets `core.hooksPath` in the nearest Git repository. The script makes its first commit before any install, so the hook is not active then. Run the install only inside the product. A product made with `--no-git` inside another repository changes the Git config of that repository when it is installed: it sets `core.hooksPath` and `vp.hooks.*` there, and the hook of the product then runs on every commit of the outer repository and refuses it, because the outer repository has no `staged` config. Remove the two keys to undo it. Never run `pnpm install` in `template/` or in `overlays/vite-plus/`: this repository has a Git config too.

### Update Vite+ and its pinned versions

`vite-plus` pins its own Vite, Vitest, Oxlint and Oxfmt, so those versions come with it and are not set in `package.json`. At the time of writing, `vite-plus` 1.12.0 pins Oxlint 1.99.0, Oxfmt 0.84.0 and Vitest 5.1.2, and `vite` is the alias `npm:@voidzero-dev/vite-plus-core@8.4.5000`. The plain product uses newer caret ranges, so the two variants can lint and format differently by one tool version. `catalog` and `overrides` stay as `vp migrate` wrote them.

1. Generate a product with `--vite-plus` and without `--no-git`: the script runs `git init` in it, so the install touches that repository only.
2. Pick a version: `npm view vite-plus version`. Read the Vite it needs: `npm view vite-plus@<version> dependencies.vite`.
3. Write both in `pnpm-workspace.yaml` under `catalog`: `vite-plus` is the version and `vite` is the alias that the last command printed. Keep `overrides` as it is.
4. Run `pnpm install`, then `pnpm typecheck`, `pnpm check`, `pnpm test`, `pnpm build` and `pnpm e2e`. Run `pnpm exec vp --version` to read the tool versions.
5. Copy `pnpm-workspace.yaml` and `pnpm-lock.yaml` into `overlays/vite-plus/`, and write the new versions in the paragraph above this list and in `tests/test_overlay_drift.py`. Run the commands of "Test the template".

### Refresh the second lockfile

`overlays/vite-plus/pnpm-lock.yaml` has to follow every change of `template/package.json` and `overlays/vite-plus/package.json`. In a product from step 1 above: copy the changed `package.json` entries (the token stays), run `pnpm install`, copy `pnpm-lock.yaml` into `overlays/vite-plus/`. `pnpm install --frozen-lockfile` in the gate run fails when the lockfile is behind.

## Pins

Pin policy of the template, tested in `tests/test_new_repo.py`. `vue-tsc` does not run on TypeScript 7, so the TypeScript and `vue-tsc` versions are exact and move by hand. An update within a range could otherwise break the typecheck.

- `typescript` and `vue-tsc` have exact versions. The root has an exact TypeScript 7 and no `vue-tsc`. `tools/vue-tsc/package.json` has TypeScript 6.0.3 and a 3.4.x `vue-tsc`.
- `packageManager` is one exact pnpm 12 version.
- Every other dependency has a caret range, and `pnpm-lock.yaml` is committed.

## Isolated typecheck

`vue-tsc` crashes on TypeScript 7, so it runs from `tools/vue-tsc/` with its own TypeScript 6.0.3, against the tsconfig of the app. A pnpm `overrides` entry for `vue-tsc>typescript` is not used: it pointed back at TypeScript 7 after later `pnpm add` and `pnpm remove` runs. The gate run checks that `typescript` in `tools/vue-tsc` is still 6.0.3 after `pnpm add nanoid` and `pnpm remove nanoid`.

## Guard test

`template/test/architectureRules.test.ts` is built from the `ts` blocks of `vue-kanon/references/guard-rows.md`, in order and with an empty line between them. Three helpers of the first block that no row uses are deleted (`SOURCE`, `importOf`, `moduleOf`), and `posix` leaves the import, because `noUnusedLocals` is on. `tests/test_skills_drift.py` does this in code and compares bytes. After a change of the pin, rebuild the file the same way until the test passes.

The rows: `VSEC-xxx-v-html`, `VSFC-029`, `VSFC-030`, `VSFC-005`, `VTOOL-003`, `VTOOL-011`, `VUI-023` and `VUI-020`. `VSEC-xxx-v-html` is a placeholder id: the Kanon has no Vue security rule yet. A row fails on a stale allowlist entry, an entry with a blank reason and a duplicate id.

## Skill copies

`template/.claude/skills/` holds byte-for-byte copies of `vue-kanon`, `kanon-pr-audit`, `core-kanon` and `typescript-kanon` from one pinned commit of codyssey-skills. `scripts/skills-manifest.json` records the commit and a hash per file. `playbooks/scripts/stack-sets.json` at that commit says what is copied: the folders of its `vue` entry (`skills` and `siblings`), without the test files and fixtures of its `exclude` entry.

```
python3 scripts/sync-skills.py                      # restore the copies from the pinned commit
python3 scripts/sync-skills.py --check              # offline: exit 1 and list every drifted, missing or extra file
python3 scripts/sync-skills.py --update --ref <sha> # move the pin and rewrite copies and manifest
```

The folder list is not kept in this repository, so a new pin brings the skills that the `vue` entry names there. No Vue rule is active yet at this pin: the rule files of `vue-kanon` are shipped as copies, and the guard rows above are the checks that run.

## Test the template

```
python3 -m unittest tests.test_new_repo tests.test_overlay_drift
python3 -m unittest tests.test_skills_drift
VUE_TEMPLATE_GATES=1 python3 -m unittest tests.test_gates -v
```

These are the checks of `.factory/recipe.yml`: `unit`, `drift` and `gates`, and a new test file has to be added there. `unit` needs neither Node nor the network. `drift` fetches the pinned commit of codyssey-skills once, into `.cache/`, and skips that comparison when the network is not there. Set `KANON_SKILLS_DIR` to a checkout to avoid the fetch. `gates` generates a product with two modules in a temp directory, runs every step of its `.factory/recipe.yml`, checks that a second `pnpm install --frozen-lockfile` leaves the lockfiles alone, and plants one violation per guard row, a stale allowlist entry, an entry without a reason, a duplicate id and a type error in a script and in a template. It needs Node 26, pnpm and the network. The same checks run on a `--vite-plus` product, with the pre-commit hook and a product inside another repository on top. The product's own end-to-end check uses port 3100.

## Prove the recipe

The factory runs the checks of `.factory/recipe.yml` (`unit`, `drift`, `gates`) from a clean clone:

The script is `factory/factory-onboard/scripts/prove-recipe.py` in the public repository [codysseydev/codyssey-skills](https://github.com/codysseydev/codyssey-skills), not in this one. Run it from a checkout of that repository:

```
python3 factory/factory-onboard/scripts/prove-recipe.py <path to this repository>
```

To prove a product, generate one and run it on that repository instead. The recipe needs a commit: commit before you prove.

## Refresh the lockfile

Generate a product, change the version there, run `pnpm install` and copy `package.json` (with its token) and `pnpm-lock.yaml` back into `template/`. The same goes for `tools/vue-tsc/`. Do not run pnpm inside `template/`.

## License

This repository is under the MIT license, see `LICENSE`. A repository made with `new-repo.py` gets no `LICENSE` file. Its owner chooses the license.
