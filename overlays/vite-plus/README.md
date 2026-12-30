# Vite+ overlay

`python3 scripts/new-repo.py ... --vite-plus` copies this folder over the product that `template/` makes. It describes the overlay and is not copied. The "Vite+" section of the root `README.md` explains the flag, the files below, and how to update the pinned versions and the lockfile.

| Path                        | Why it differs                                                                                              |
| --------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `overlay.json`              | Lists `.oxlintrc.json` and `.oxfmtrc.json`, the files of the product that Vite+ does not read               |
| `vite.config.ts`            | Holds the `lint`, `fmt` and `staged` settings that the two deleted files held                               |
| `package.json`              | `vp` in the scripts, `prepare`, no direct Oxlint, Oxfmt, `oxlint-tsgolint` or Vitest, `vite` and `vite-plus` from the catalog |
| `pnpm-workspace.yaml`       | The `catalog` and `overrides` that `vp migrate` writes                                                       |
| `pnpm-lock.yaml`            | Resolves the packages above. A lockfile of the template does not fit                                        |
| `.vite-hooks/pre-commit`    | `vp staged`                                                                                                  |
| `playwright.config.ts`      | `vp build` and `vp preview`                                                                                  |
| `.github/dependabot.yml`    | `vite` and `vite-plus` move by hand                                                                          |
| `docs/TOOLING.md`           | The lint and format notes of a Vite+ product                                                                 |

Rules for this folder:

- A file is here only when it has to differ from `template/`. A new line in a shared file goes in `template/`.
- Script names, rules, overrides and rule-id comments are those of the plain product. `tests/test_overlay_drift.py` lists the exceptions.
- No `.oxlintrc.json`, no `.oxfmtrc.json` (VTOOL-009, VTOOL-010) and no `declare module '*.vue'` (VTOOL-005, VTOOL-014).
- `typeCheck` stays `false`: `vp check` does not typecheck `.vue` files. `vue-tsc` runs as `pnpm typecheck`.
- Test files import from `'vite-plus/test'`. The script rewrites the imports of the template, so `template/` keeps `'vitest'`.
- `catalog` and `overrides` stay as `vp migrate` wrote them. `vite-plus` 1.12.0 pins Oxlint 1.99.0, Oxfmt 0.84.0 and Vitest 5.1.2.
- Never run `pnpm install` in this folder. The `prepare` script runs `vp config`, which sets `core.hooksPath` in the nearest Git repository.
