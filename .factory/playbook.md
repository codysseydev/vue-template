# Factory project file: vue-template

Holds the specifics of vue-template for the factory playbook in codysseydev/codyssey-skills (`playbooks/factory.md`). A PR that changes a check command or the local setup updates this file in the same change.

## Checks

The gates are the checks in `.factory/recipe.yml`: `unit` (`tests.test_new_repo` and `tests.test_overlay_drift`), `drift` (`tests.test_skills_drift`) and `gates` (`tests.test_gates`, with `VUE_TEMPLATE_GATES=1`). Together they run every test file in `tests/`. A new test file has to be added to one of them by hand, because each check names its files. A test in `tests/test_gates.py` fails when a file is in no check or in two, and the same file holds the exact commands of the recipe, so a change of the recipe changes that file too. That test runs as part of `gates`. For a quick look, run `python3 -m unittest tests.test_gates.RecipeShapeTest`. This repository is a template and not an app, so nothing runs at the root besides the recipe.

The `gates` check generates a plain product and a `--vite-plus` product, both with `--modules Clients,SessionPacks`, in temp directories. For each one it does the following:

- Runs every step of the product's own recipe (`install`, `browser`, `typecheck`, `check`, `test`, `build`, `e2e`).
- Checks that a second `pnpm install --frozen-lockfile` leaves the lockfiles alone.
- Plants one violation per guard row and expects the guard test to name that row, then a stale allowlist entry, an entry without a reason and a duplicate id.
- Plants a type error in a script and one in a template, and expects `typecheck` to fail.
- Checks that `typescript` stays at 6.0.3 in `tools/vue-tsc` of the product after `pnpm add` and `pnpm remove`.

For the `--vite-plus` product it also checks the pre-commit hook, and what an install does to the Git config when the product sits inside another repository.

A skipped test also exits 0, so read the output: no check should report skipped tests. Without `VUE_TEMPLATE_GATES=1` the gate run is skipped, and `drift` skips its comparison with the source when codysseydev/codyssey-skills cannot be reached.

## Review

Review the diff of `template/`, `module-template/`, `overlays/`, `scripts/` and `tests/` with `kanon-pr-audit`. `vue-kanon` is the rulebook for code under `template/`. A generated product must pass its own recipe, so a change to `template/`, `module-template/` or `overlays/` is confirmed by the `gates` check, not by `unit` and `drift` alone. `template/.factory/recipe.yml` is the recipe that every generated product gets. It is not the recipe of this repository.

The files in `template/.claude/skills/` are copies and are never edited by hand: review the upstream change, not the copy. `scripts/skills-manifest.json` names the pinned commit of codysseydev/codyssey-skills. A rule change goes upstream first and comes back by moving the pin:

1. `python3 scripts/sync-skills.py --update --ref <sha>` rewrites the copies and the manifest. Pin only a commit that is on `main` of codyssey-skills.
2. Write the new commit in `tests/test_skills_drift.py`, which holds it as an exact value.
3. Rebuild `template/test/architectureRules.test.ts` from the `ts` blocks of `template/.claude/skills/vue-kanon/references/guard-rows.md`, as the section "Guard test" of the README says. The `drift` check fails until the two match.
4. When the new pin adds, removes or renames a guard row, change `ROW_IDS` in `tests/test_skills_drift.py`, the planted rows in `tests/test_gates.py` and the row list in the README too.

## Scaffolding

`python3 scripts/new-repo.py --name <name> --slug <slug> --pitch <line> --target <dir> [--modules A,B] [--date YYYY-MM-DD] [--vite-plus] [--no-git]` builds a product repository. Use it to try a change of the template by hand. The target must be missing or empty, and it belongs outside this repository. There is no implementer agent.

A change of a dependency needs both lockfiles. Follow "Refresh the lockfile" in the README for `template/`, then "Refresh the second lockfile" for `overlays/vite-plus/`.

## Local setup

No dependency install. Do not run pnpm inside `template/` or `overlays/vite-plus/`. What each check needs:

- `unit`: Python 3.9 or newer (standard library only) and Git 2.28 or newer.
- `drift`: the same, and the pinned commit of codyssey-skills. It reads the commit from the checkout that `KANON_SKILLS_DIR` names, or else fetches it once into `.cache/` (gitignored), so a fresh clone needs the network.
- `gates`: the same as `unit`, a Git `user.name` and `user.email`, Node 26, pnpm, a free port 3100 on 127.0.0.1, and the network for the packages and for the headless Chromium of Playwright.

## Cleanup

The recipe has no teardown step. The `gates` check removes its temp directories when it ends, also when a step fails. The Chromium download stays in the browser cache of Playwright, which other projects share.

A run that is killed halfway can leave two things behind:

1. The server of an end-to-end check. `lsof -nP -iTCP:3100 -sTCP:LISTEN` shows it. First make sure that it does not belong to a gate run in another worktree or to another project, then stop it by its process id.
2. Temp directories. `find "${TMPDIR:-/tmp}/" -maxdepth 3 \( -path '*/tmp*/vue-template-gates-*' -o -path '*/tmp*/outer/with*-git' \) -prune -print 2>/dev/null` lists the products in them.

`.cache/` is gitignored and may stay.

## Notes

The end-to-end check of a product always uses port 3100 and fails when the port is taken. Two gate runs on one machine at the same time therefore clash, and so does any other project on that port. Run one at a time. An error that names port 3100 is a busy port and not a fault of the template.

No check runs the workflows in `template/.github/workflows/`. The product is a static single-page app: the template has no Dockerfile, and no check starts the development server. After a change to `template/vite.config.ts` or `template/src/main.ts`, generate a product, run `pnpm dev` and open `/health` by hand.

The README holds the flag and token reference.

## Post-merge

After a merge, the archive run reads the deploy check on the merge commit and looks for new Sentry issues. This repository has neither: it is not deployed and reports to no Sentry project.

- Deploy check: none
- Sentry: none
