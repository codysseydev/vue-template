# Factory project file: vue-template

Holds the specifics of vue-template for the factory playbook in codysseydev/codyssey-skills (`playbooks/factory.md`). A PR that changes a check command or the local setup updates this file in the same change.

## Checks

The gates are the checks in `.factory/recipe.yml`: `unit` (`python3 -m unittest discover -s tests`, which skips the gate run), `drift` (`python3 scripts/sync-skills.py --check`, offline) and `gates` (`VUE_TEMPLATE_GATES=1 python3 -m unittest tests.test_gates -v`). This repository is a template and not an app, so nothing runs at the root besides the recipe. The `gates` check generates a product with `--modules Clients,SessionPacks` in a temp directory, runs every step of that product's own recipe, checks that a second `pnpm install --frozen-lockfile` leaves the lockfile alone, plants one violation per guard row and expects the guard test to name that row, and checks that `typescript` stays at 6.0.3 in `tools/vue-tsc` after `pnpm add` and `pnpm remove`.

## Review

Review the diff of `template/`, `module-template/`, `scripts/` and `tests/` with `kanon-pr-audit`. `vue-kanon` is the rulebook for code under `template/`. The files in `template/.claude/skills/` are copies: review the upstream change, not the copy.

## Scaffolding

`python3 scripts/new-repo.py --name <name> --slug <slug> --pitch <line> --target <dir> [--modules A,B] [--date YYYY-MM-DD] [--vite-plus] [--no-git]` builds a product repository. Use it to try a change of the template by hand.

## Local setup

Needs Python 3 (standard library only), and for `gates` Node 26, pnpm and the network. Do not run pnpm inside `template/`.

## Cleanup

The `gates` check removes its temp directory. `.cache/` is gitignored and may stay.

## Notes

None yet.

## Post-merge

After the PR merges, the archive run reads the deploy check on the merge commit and looks for new Sentry issues. Name the check run and the Sentry project here, or leave `none`. The deploy check is never a GitHub Actions job, so a check run from GitHub Actions counts as not exercised.

- Deploy check: none
- Sentry: none
