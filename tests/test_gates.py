"""Gate run: generate a sample product, run every step of its .factory/recipe.yml, then plant violations.

Needs Node 26, pnpm and the network, and takes several minutes, so it only runs when VUE_TEMPLATE_GATES=1:
    VUE_TEMPLATE_GATES=1 python3 -m unittest tests.test_gates -v

GateRunMixin holds the checks. A subclass sets EXTRA_ARGS (flags of new-repo.py) and ENABLED. GateRunTest is the plain
product; GateRunVitePlusTest runs the same checks on a --vite-plus product once overlays/vite-plus/ exists."""
import contextlib, json, os, re, shutil, subprocess, sys, tempfile, time, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import git_settings  # turns off the background maintenance of Git

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPT = os.path.join(REPO, "scripts", "new-repo.py")
GUARD_TEST = "test/architectureRules.test.ts"
STEP_TIMEOUT = 1800
GATES_ON = os.environ.get("VUE_TEMPLATE_GATES") == "1"
# The recipe has to set these itself, so a value in the caller's shell cannot hide a missing one.
STRIPPED_ENV = ("VUE_TEMPLATE_GATES", "NODE_OPTIONS", "GIT_DIR", "GIT_WORK_TREE", "VITE_API_BASE_URL", "CI")
# The product's own end-to-end check uses 3100. This module starts no server and never uses 3000 or 8000.
GIT_ID = ("-c", "user.name=Gate Run", "-c", "user.email=gate-run@example.test", "-c", "commit.gpgsign=false")


def parse_recipe(path):
    """Reads the restricted recipe shape: sections, `- name:` lines and one-line `run:` lines.
    Returns a list of (section, name, command) in file order."""
    steps, section, name = [], None, None
    with open(path, encoding="utf-8") as f:
        for number, line in enumerate(f.read().splitlines(), 1):
            if not line.strip() or line.lstrip().startswith("#") or line == "version: 1":
                continue
            if m := re.fullmatch(r"(setup|checks|teardown):(?: \[\])?", line):
                section = m.group(1)
            elif m := re.fullmatch(r"  - name: (.+)", line):
                name = m.group(1).strip()
            elif m := re.fullmatch(r"    run: (.+)", line):
                steps.append((section, name, m.group(1).strip()))
            else:
                raise ValueError(f"{path}:{number}: not in the recipe shape: {line!r}")
    return steps


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return f.read()


class RecipeShapeTest(unittest.TestCase):
    """Always runs."""

    def test_the_root_recipe_has_unit_drift_and_gates_and_only_gates_starts_the_gate_run(self):
        steps = {name: command for _, name, command in parse_recipe(os.path.join(REPO, ".factory", "recipe.yml"))}
        self.assertEqual(["unit", "drift", "gates"], list(steps))
        self.assertEqual("python3 -m unittest tests.test_new_repo tests.test_overlay_drift", steps["unit"])
        self.assertEqual("python3 -m unittest tests.test_skills_drift", steps["drift"])
        self.assertEqual("VUE_TEMPLATE_GATES=1 python3 -m unittest tests.test_gates -v", steps["gates"])

    def test_every_test_file_is_named_by_exactly_one_check_of_the_root_recipe(self):
        commands = " ".join(command for section, _, command in parse_recipe(os.path.join(REPO, ".factory", "recipe.yml")) if section == "checks")
        files = [name[:-3] for name in os.listdir(os.path.join(REPO, "tests")) if re.fullmatch(r"test_\w+\.py", name)]
        self.assertEqual(sorted(files), sorted(re.findall(r"\btests\.(test_\w+)", commands)))

    def test_the_recipe_of_a_product_has_install_typecheck_check_test_and_build_in_order(self):
        names = [name for _, name, _ in parse_recipe(os.path.join(REPO, "template", ".factory", "recipe.yml"))]
        positions = [names.index(step) for step in ("install", "typecheck", "check", "test", "build")]
        self.assertEqual(sorted(positions), positions, names)

    def test_the_parser_reads_a_recipe_and_rejects_a_line_outside_the_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "recipe.yml")
            with open(path, "w", encoding="utf-8") as f:
                f.write("version: 1\nsetup:\n  - name: a\n    run: echo a\nchecks:\n  - name: b\n    run: echo b && echo c\nteardown: []\n")
            self.assertEqual([("setup", "a", "echo a"), ("checks", "b", "echo b && echo c")], parse_recipe(path))
            with open(path, "w", encoding="utf-8") as f:
                f.write("version: 1\nchecks:\n  - name: b\n    run: |\n      echo b\n")
            with self.assertRaises(ValueError):
                parse_recipe(path)


class GateRunMixin:
    """Not collected on its own: a subclass adds unittest.TestCase and the three class attributes."""
    EXTRA_ARGS = ()
    SLUG = "gate-run"
    NAME, MODULES = "Sample Product", "Clients,SessionPacks"
    # Over 82 characters and with an apostrophe and a quote: each one breaks a pitch written into a TypeScript string.
    PITCH = "The gate run's \"sample\" pitch, long enough to pass one hundred columns if it ever lands in a TypeScript string."
    # The command that runs one test file. Vite+ ships its own Vitest and has no vitest binary.
    TEST_RUNNER = "./node_modules/.bin/vitest run"
    installed = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.repo = os.path.join(cls.tmp.name, cls.SLUG)
        cls.env = {k: v for k, v in os.environ.items() if k not in STRIPPED_ENV}
        made = subprocess.run([sys.executable, SCRIPT, "--name", cls.NAME, "--slug", cls.SLUG, "--pitch", cls.PITCH, "--target", cls.repo,
                               "--no-git", "--modules", cls.MODULES, *cls.EXTRA_ARGS], capture_output=True, text=True)
        if made.returncode != 0:
            raise AssertionError(f"new-repo.py exited {made.returncode}: {made.stdout}{made.stderr}")
        for args in (("init", "-q", "-b", "main"), ("add", "-A"), ("commit", "-q", "-m", "Gate run")):
            done = subprocess.run(["git", *GIT_ID, *args], cwd=cls.repo, capture_output=True, text=True, env=cls.env)
            if done.returncode != 0:
                raise AssertionError(f"git {' '.join(args)}: {done.stdout}{done.stderr}")
        cls.steps = parse_recipe(os.path.join(cls.repo, ".factory", "recipe.yml"))

    @classmethod
    def tearDownClass(cls):
        for section, name, command in getattr(cls, "steps", []):
            if section == "teardown":
                cls.sh(command)
        cls.tmp.cleanup()

    @classmethod
    def sh(cls, command, cwd=None, timeout=STEP_TIMEOUT):
        return subprocess.run(command, shell=isinstance(command, str), cwd=cwd or cls.repo, env=cls.env, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)

    def command_of(self, step):
        found = [command for _, name, command in self.steps if name == step]
        self.assertEqual(1, len(found), f"the recipe has to have exactly one step named {step}")
        return found[0]

    def require_installed(self):
        if not type(self).installed:
            self.fail("test_01 did not finish the recipe, so nothing is installed")

    def lockfiles(self):
        found = {}
        for base, dirs, names in os.walk(self.repo):
            dirs[:] = [d for d in dirs if d not in ("node_modules", ".git")]
            for name in names:
                if name == "pnpm-lock.yaml":
                    with open(os.path.join(base, name), "rb") as f:
                        found[os.path.relpath(os.path.join(base, name), self.repo)] = f.read()
        return found

    @contextlib.contextmanager
    def planted(self, files=None, edits=None):
        """Writes new files and replaces the text of existing ones, and puts every byte back afterwards."""
        saved, created = {}, []
        try:
            for rel, text in (files or {}).items():
                path = os.path.join(self.repo, rel)
                self.assertFalse(os.path.exists(path), f"{rel} exists already")
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text)
                created.append(path)
            for rel, change in (edits or {}).items():
                path = os.path.join(self.repo, rel)
                with open(path, "rb") as f:
                    saved[path] = f.read()
                text = saved[path].decode("utf-8")
                changed = change(text)
                self.assertNotEqual(text, changed, f"the edit of {rel} changed nothing")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(changed)
            yield
        finally:
            for path, data in saved.items():
                with open(path, "wb") as f:
                    f.write(data)
            for path in created:
                os.remove(path)

    def guard(self):
        """Runs the guard test. Returns (exit code, {failed test title: failure text}, console output)."""
        out = os.path.join(self.tmp.name, "guard.json")
        if os.path.exists(out):
            os.remove(out)
        run = self.sh(f"{self.TEST_RUNNER} {GUARD_TEST} --reporter=default --reporter=json --outputFile.json={out}")
        failed = {}
        if os.path.exists(out):
            with open(out, encoding="utf-8") as f:
                report = json.load(f)
            for file in report["testResults"]:
                for test in file["assertionResults"]:
                    if test["status"] == "failed":
                        failed[test["title"]] = "\n".join(test.get("failureMessages", []))
        return run.returncode, failed, run.stdout

    def fix_text(self, row_id):
        text = read(self.repo, GUARD_TEST)
        m = re.search(r"id: '" + re.escape(row_id) + r"',.*?\bfix:\s*'((?:[^'\\]|\\.)*)',?\s*\}\)", text, re.S)
        self.assertIsNotNone(m, f"no fix text for {row_id} in {GUARD_TEST}")
        return re.sub(r"\\(.)", r"\1", m.group(1))

    def assert_row_fails(self, row_id, files=None, edits=None, path=None):
        with self.planted(files, edits):
            code, failed, output = self.guard()
        title = f"{row_id} finds no violation"
        self.assertNotEqual(0, code, output[-3000:])
        self.assertEqual([title], sorted(failed), f"only the row {row_id} may fail\n{output[-3000:]}")
        message = failed[title] + "\n" + output
        self.assertIn(row_id, message)
        self.assertIn(self.fix_text(row_id), message, f"the failure of {row_id} shows no fix line\n{output[-3000:]}")
        if path:
            self.assertIn(path, message)

    # The tests run in file order of their names: the first installs and runs every step.

    def test_01_every_recipe_step_passes_and_a_second_frozen_install_leaves_the_lockfiles_alone(self):
        node = self.sh("node -v")
        self.assertTrue(node.stdout.startswith("v26."), f"Node 26 has to be first on PATH, got {node.stdout!r}")
        before = self.lockfiles()
        self.assertIn("pnpm-lock.yaml", before)
        for section, name, command in self.steps:
            if section == "teardown":
                continue
            start = time.time()
            run = self.sh(command)
            print(f"{self.SLUG} {section}/{name}: exit {run.returncode} in {time.time() - start:.1f}s", flush=True)
            self.assertEqual(0, run.returncode, f"{section}/{name}: {command}\n{run.stdout[-4000:]}")
        type(self).installed = True
        again = self.sh("pnpm install --frozen-lockfile")
        self.assertEqual(0, again.returncode, again.stdout[-3000:])
        self.assertEqual(before, self.lockfiles(), "a lockfile changed")
        self.assertEqual("", self.sh("git status --porcelain").stdout, "the recipe left files that git does not ignore")

    def test_02_the_isolated_package_runs_typescript_6_0_3(self):
        self.require_installed()
        run = self.sh("node -p \"require('typescript/package.json').version\"", cwd=os.path.join(self.repo, "tools", "vue-tsc"))
        self.assertEqual("6.0.3", run.stdout.strip(), run.stdout)

    def test_03_the_guard_test_passes_on_the_clean_product(self):
        self.require_installed()
        code, failed, output = self.guard()
        self.assertEqual((0, {}), (code, failed), output[-3000:])

    def test_04_row_v_html(self):
        self.require_installed()
        self.assert_row_fails("VSEC-xxx-v-html", files={"src/components/PlantedHtml.vue": '<template>\n  <div v-html="raw"></div>\n</template>\n'},
                              path="src/components/PlantedHtml.vue:2")

    def test_05_row_v_for_without_a_key(self):
        self.require_installed()
        self.assert_row_fails("VSFC-029", files={"src/components/PlantedList.vue": '<template>\n  <ul><li v-for="n in [1, 2]">{{ n }}</li></ul>\n</template>\n'},
                              path="src/components/PlantedList.vue:2")

    def test_06_row_v_if_with_v_for(self):
        self.require_installed()
        self.assert_row_fails("VSFC-030", files={"src/components/PlantedLoop.vue": '<template>\n  <ul><li v-for="n in [1, 2]" :key="n" v-if="n">{{ n }}</li></ul>\n</template>\n'},
                              path="src/components/PlantedLoop.vue:2")

    def test_07_row_one_word_component_name(self):
        self.require_installed()
        self.assert_row_fails("VSFC-005", files={"src/components/Card.vue": "<template>\n  <section>Card</section>\n</template>\n"},
                              path="src/components/Card.vue")

    def test_08_row_typecheck_pin(self):
        self.require_installed()
        self.assert_row_fails("VTOOL-003", edits={"tools/vue-tsc/package.json": lambda t: t.replace('"typescript": "6.0.3"', '"typescript": "^6.0.3"')},
                              path="tools/vue-tsc/package.json")

    def test_09_row_pnpm_pin(self):
        self.require_installed()
        self.assert_row_fails("VTOOL-011", edits={"package.json": lambda t: re.sub(r'"packageManager":\s*"pnpm@(\d+)\.\d+\.\d+[^"]*"', r'"packageManager": "pnpm@^\1.0.0"', t)},
                              path="package.json")

    def test_10_row_image_without_alt(self):
        self.require_installed()
        self.assert_row_fails("VUI-023", files={"src/components/PlantedImage.vue": '<template>\n  <img src="/logo.svg">\n</template>\n'},
                              path="src/components/PlantedImage.vue:2")

    def test_11_row_click_listener_on_a_div(self):
        self.require_installed()
        self.assert_row_fails("VUI-020", files={"src/components/PlantedClick.vue": '<template>\n  <div @click="go">Go</div>\n</template>\n\n<script setup lang="ts">\nconst go = (): void => {};\n</script>\n'},
                              path="src/components/PlantedClick.vue:2")

    def test_12_a_stale_allowlist_entry_fails(self):
        self.require_installed()
        edit = lambda t: t.replace("allowlist: [],", "allowlist: [{ key: 'src/components/Gone.vue', reason: 'was fixed long ago' }],", 1)
        with self.planted(edits={GUARD_TEST: edit}):
            code, failed, output = self.guard()
        self.assertNotEqual(0, code, output[-3000:])
        self.assertEqual(1, len(failed), output[-3000:])
        self.assertIn('allowlist entry "src/components/Gone.vue" (was fixed long ago) matches no violation: delete the entry.', "\n".join(failed.values()) + output)

    def test_13_an_allowlist_entry_without_a_reason_fails(self):
        self.require_installed()
        edit = lambda t: t.replace("allowlist: [],", "allowlist: [{ key: 'src/components/Gone.vue', reason: '  ' }],", 1)
        with self.planted(edits={GUARD_TEST: edit}):
            code, failed, output = self.guard()
        self.assertNotEqual(0, code, output[-3000:])
        self.assertIn('allowlist entry "src/components/Gone.vue" has no reason.', "\n".join(failed.values()) + output)

    def test_14_a_duplicate_row_id_fails(self):
        self.require_installed()
        edit = lambda t: t.replace("id: 'VSFC-030',", "id: 'VSFC-029',", 1)
        with self.planted(edits={GUARD_TEST: edit}):
            code, failed, output = self.guard()
        self.assertNotEqual(0, code, output[-3000:])
        self.assertIn("VSFC-029 is the id of more than one row. Give each row its own id.", "\n".join(failed.values()) + output)

    def test_15_the_typecheck_step_fails_on_a_type_error_in_a_script(self):
        self.require_installed()
        broken = '<script setup lang="ts">\nconst count: number = "one";\n</script>\n\n<template>\n  <p>{{ count }}</p>\n</template>\n'
        with self.planted(files={"src/components/PlantedScript.vue": broken}):
            run = self.sh(self.command_of("typecheck"))
        self.assertNotEqual(0, run.returncode, run.stdout[-3000:])
        self.assertIn("PlantedScript.vue", run.stdout)

    def test_16_the_typecheck_step_fails_on_a_type_error_in_a_template(self):
        self.require_installed()
        broken = '<script setup lang="ts">\nconst count = 1;\n</script>\n\n<template>\n  <p>{{ count.toUpperCase() }}</p>\n</template>\n'
        with self.planted(files={"src/components/PlantedTemplate.vue": broken}):
            run = self.sh(self.command_of("typecheck"))
        self.assertNotEqual(0, run.returncode, run.stdout[-3000:])
        self.assertIn("PlantedTemplate.vue", run.stdout)

    def test_17_the_typecheck_step_passes_again_after_the_plants_are_gone(self):
        self.require_installed()
        run = self.sh(self.command_of("typecheck"))
        self.assertEqual(0, run.returncode, run.stdout[-3000:])

    def test_18_typescript_in_the_isolated_package_survives_an_add_and_a_remove(self):
        self.require_installed()
        try:
            for command in ("pnpm add nanoid", "pnpm remove nanoid"):
                run = self.sh(command)
                self.assertEqual(0, run.returncode, f"{command}\n{run.stdout[-3000:]}")
            version = self.sh("node -p \"require('typescript/package.json').version\"", cwd=os.path.join(self.repo, "tools", "vue-tsc"))
            self.assertEqual("6.0.3", version.stdout.strip(), version.stdout)
        finally:
            self.sh("git checkout -- .")


@unittest.skipUnless(GATES_ON, "set VUE_TEMPLATE_GATES=1 to run the gate run")
class GateRunTest(GateRunMixin, unittest.TestCase):
    SLUG = f"vue-template-gates-{os.getpid()}"


VITE_PLUS_ON = GATES_ON and os.path.isdir(os.path.join(REPO, "overlays", "vite-plus"))


@unittest.skipUnless(VITE_PLUS_ON, "needs VUE_TEMPLATE_GATES=1 and overlays/vite-plus/")
class GateRunVitePlusTest(GateRunMixin, unittest.TestCase):
    """The same checks on a --vite-plus product, and the checks that only the variant has: the pre-commit hook and the
    files that the overlay deletes. The recipe of the variant names its steps like the plain one, because the script
    names are the same."""
    SLUG = f"vue-template-gates-vp-{os.getpid()}"
    EXTRA_ARGS = ("--vite-plus",)
    TEST_RUNNER = "./node_modules/.bin/vp test run"

    def commit(self, message):
        return self.sh(["git", *GIT_ID, "commit", "-q", "-m", message])

    def test_19_the_install_points_git_at_the_hooks_and_the_deleted_configs_are_gone(self):
        self.require_installed()
        self.assertEqual(".vite-hooks/_", self.sh("git config --local core.hooksPath").stdout.strip())
        for rel in (".oxlintrc.json", ".oxfmtrc.json"):
            self.assertFalse(os.path.exists(os.path.join(self.repo, rel)), rel)
        self.assertNotIn("declare module", "".join(read(self.repo, f) for f in os.listdir(self.repo) if f.endswith(".d.ts")))
        for name in ("vitest", "oxlint", "oxfmt", "oxlint-tsgolint"):
            self.assertNotIn(f'"{name}"', read(self.repo, "package.json"), name)

    def test_20_git_commit_runs_the_hook_and_refuses_a_lint_error(self):
        self.require_installed()
        head = self.sh("git rev-parse HEAD").stdout
        planted = os.path.join(self.repo, "src", "PlantedHook.ts")
        try:
            with open(planted, "w", encoding="utf-8") as f:
                f.write("export const planted = (value: any): number => value;\n")
            self.assertEqual(0, self.sh("git add src/PlantedHook.ts").returncode)
            refused = self.commit("A lint error")
            self.assertNotEqual(0, refused.returncode, refused.stdout[-3000:])
            self.assertIn("no-explicit-any", refused.stdout)
            self.assertEqual(head, self.sh("git rev-parse HEAD").stdout, "the commit went through")
            with open(planted, "w", encoding="utf-8") as f:
                f.write("export const planted = 1;\n")
            self.assertEqual(0, self.sh("git add src/PlantedHook.ts").returncode)
            accepted = self.commit("A clean file")
            self.assertEqual(0, accepted.returncode, accepted.stdout[-3000:])
            self.assertNotEqual(head, self.sh("git rev-parse HEAD").stdout)
        finally:
            self.sh("git reset -q --hard " + head.strip())
            self.sh("git clean -fdq src")

    def test_21_the_hook_fixes_what_the_formatter_would_change(self):
        self.require_installed()
        head = self.sh("git rev-parse HEAD").stdout.strip()
        planted = os.path.join(self.repo, "src", "PlantedFormat.ts")
        try:
            with open(planted, "w", encoding="utf-8") as f:
                f.write('export const planted = "double quotes";\n')
            self.assertEqual(0, self.sh("git add src/PlantedFormat.ts").returncode)
            accepted = self.commit("A file in the wrong style")
            self.assertEqual(0, accepted.returncode, accepted.stdout[-3000:])
            self.assertEqual("export const planted = 'double quotes';\n", self.sh("git show HEAD:src/PlantedFormat.ts").stdout)
        finally:
            self.sh("git reset -q --hard " + head)
            self.sh("git clean -fdq src")

    def test_22_vp_check_passes_a_type_error_in_a_vue_script_and_the_typecheck_step_reports_it(self):
        self.require_installed()
        broken = "<script setup lang=\"ts\">\nconst count: number = 'one';\n</script>\n\n<template>\n  <p>{{ count }}</p>\n</template>\n"
        with self.planted(files={"src/components/PlantedScript.vue": broken}):
            check = self.sh("pnpm exec vp check --deny-warnings")
            typecheck = self.sh(self.command_of("typecheck"))
        self.assertEqual(0, check.returncode, check.stdout[-3000:])
        self.assertNotEqual(0, typecheck.returncode, typecheck.stdout[-3000:])
        self.assertIn("PlantedScript.vue", typecheck.stdout)

    def test_23_a_rewritten_test_file_is_formatted(self):
        self.require_installed()
        text = read(self.repo, "src", "api", "errors.test.ts")
        self.assertIn("from 'vite-plus/test'", text)
        self.assertNotIn("from 'vitest'", text)
        self.assertEqual(0, self.sh("pnpm exec vp fmt --check").returncode)


@unittest.skipUnless(VITE_PLUS_ON, "needs VUE_TEMPLATE_GATES=1 and overlays/vite-plus/")
class VitePlusInsideAnotherRepositoryTest(unittest.TestCase):
    """`vp config` runs from the `prepare` script of `pnpm install` and sets core.hooksPath in the nearest Git repository."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = {k: v for k, v in os.environ.items() if k not in STRIPPED_ENV}
        self.outer = os.path.join(self.tmp.name, "outer")
        os.makedirs(self.outer)
        self.git(self.outer, "init", "-q", "-b", "main")
        self.before = self.config(self.outer)

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, cwd, *args):
        done = subprocess.run(["git", *GIT_ID, *args], cwd=cwd, capture_output=True, text=True, env=self.env)
        self.assertEqual(0, done.returncode, done.stderr)
        return done.stdout

    def config(self, cwd):
        return sorted(self.git(cwd, "config", "--local", "--list").splitlines())

    def make_and_install(self, name, *flags):
        target = os.path.join(self.outer, name)
        made = subprocess.run([sys.executable, SCRIPT, "--name", "Sample Product", "--slug", name, "--pitch", "One line.",
                               "--target", target, "--vite-plus", *flags], capture_output=True, text=True, env=self.env)
        self.assertEqual(0, made.returncode, made.stdout + made.stderr)
        install = subprocess.run("pnpm install --frozen-lockfile", shell=True, cwd=target, env=self.env, text=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=STEP_TIMEOUT)
        self.assertEqual(0, install.returncode, install.stdout[-3000:])
        return target

    def test_a_product_with_its_own_repository_leaves_the_outer_repository_alone(self):
        target = self.make_and_install("with-git")
        self.assertEqual(".vite-hooks/_", self.git(target, "config", "--local", "core.hooksPath").strip())
        self.assertEqual(self.before, self.config(self.outer))

    def test_a_product_made_with_no_git_inside_a_repository_changes_the_config_of_that_repository(self):
        """Recorded behaviour, not a wish: the README of this repository warns about it."""
        self.make_and_install("without-git", "--no-git")
        added = sorted(set(self.config(self.outer)) - set(self.before))
        self.assertEqual(["core.hookspath=without-git/.vite-hooks/_", "vp.hooks.dir=.vite-hooks", "vp.hooks.prefix=without-git"], added)


if __name__ == "__main__":
    unittest.main()
