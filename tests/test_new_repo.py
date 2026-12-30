"""Builds sample repositories from fixture templates (the script) and from the real template (the template).
Needs no Node. The tests of the real template fail until template/ and module-template/ are complete."""
import contextlib, hashlib, importlib.util, io, json, os, re, shutil, stat, subprocess, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import git_settings  # turns off the background maintenance of Git

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPT = os.path.join(REPO, "scripts", "new-repo.py")
REAL_TEMPLATE = os.path.join(REPO, "template")
REAL_MODULE_TEMPLATE = os.path.join(REPO, "module-template")
EM_DASH = chr(0x2014)
TOKEN_RE = re.compile(r"\{\{[A-Z][A-Z0-9_]*\}\}")
GIT_ENV = {
    "GIT_AUTHOR_NAME": "Test Author", "GIT_AUTHOR_EMAIL": "author@example.test",
    "GIT_COMMITTER_NAME": "Test Committer", "GIT_COMMITTER_EMAIL": "committer@example.test",
    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
}

spec = importlib.util.spec_from_file_location("new_repo", SCRIPT)
new_repo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(new_repo)

# Written in parts, so this file does not match its own checks.
PRIVATE_PATH_RE = re.compile("/Use" + "rs/|/private" + "/tmp/")
BANNED_WORD_RE = re.compile("incid" + "ent", re.I)


def write(path, text="", mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    if mode is not None:
        os.chmod(path, mode)


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return f.read()


def all_paths(root):
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in dirs + files:
            yield os.path.join(base, name)


def file_texts(root):
    for path in all_paths(root):
        if os.path.isfile(path) and not os.path.islink(path):
            try:
                yield path, read(path)
            except UnicodeDecodeError:
                continue


def tracked_files(root):
    """Relative paths of the files in root, without the folders that new-repo.py never copies."""
    found = []
    for base, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in new_repo.SKIP_NAMES and d != ".git"]
        found += [os.path.relpath(os.path.join(base, n), root) for n in names if n not in new_repo.SKIP_NAMES]
    return sorted(found)


SKILL_BYTES = b"---\r\nname: fixture-skill\r\n---\r\nKeep {{PRODUCT_NAME}} and {{NOT_A_TOKEN}} as they are.\r\n"


def build_fixture_template(root):
    """A small tokenized app with the traps the script must handle: a symlinked directory, a mode bit, a binary,
    build dirs, a skill copy with tokens in it, and folders under src/."""
    write(os.path.join(root, "package.json"), '{\n  "name": "{{PRODUCT_SLUG}}-frontend",\n  "description": "{{PRODUCT_PITCH}}"\n}\n')
    write(os.path.join(root, "tsconfig.jsonc"), '{ "note": "{{PRODUCT_NAME}}" }\n')
    write(os.path.join(root, "README.md"), "# {{PRODUCT_NAME}}\n\n{{PRODUCT_PITCH}}\n\nCreated {{DATE}} as {{PRODUCT_SLUG}}.\n")
    write(os.path.join(root, "docs", "{{PRODUCT_SLUG}}-notes.md"), "Notes for {{PRODUCT_NAME}}\n")
    write(os.path.join(root, "src", "features", "health", "HealthPanel.vue"), "<template><section>Health</section></template>\n")
    write(os.path.join(root, "src", "features", "health", "health.test.ts"), "import { expect, it } from 'vitest';\nit('runs', () => expect(1).toBe(1));\n")
    for folder in ("api", "components", "stores", "router", "widgets"):
        write(os.path.join(root, "src", folder, "index.ts"), "export {};\n")
    write(os.path.join(root, ".ai", "rules", "structure.md"), "# Rules for {{PRODUCT_NAME}}\n")
    os.makedirs(os.path.join(root, ".claude"), exist_ok=True)
    os.symlink("../.ai/rules", os.path.join(root, ".claude", "rules"))
    write(os.path.join(root, "bin", "run.sh"), "#!/bin/sh\necho {{PRODUCT_SLUG}}\n", mode=0o755)
    skill = os.path.join(root, ".claude", "skills", "fixture-skill")
    os.makedirs(skill)
    with open(os.path.join(skill, "SKILL.md"), "wb") as f:
        f.write(SKILL_BYTES)
    with open(os.path.join(root, "logo.bin"), "wb") as f:
        f.write(b"\x89PNG\xff\xfe\x00{{PRODUCT_NAME}}\x80")
    for junk in ("node_modules/pkg/index.js", "src/__pycache__/x.pyc", "src/features/health/node_modules/y.js"):
        write(os.path.join(root, *junk.split("/")), "junk {{PRODUCT_NAME}}\n")
    write(os.path.join(root, ".DS_Store"), "junk")
    return root


def build_fixture_module_template(root):
    write(os.path.join(root, "src", "features", "{{MODULE}}", "{{MODULE_PASCAL}}Panel.vue"),
          "<template><section>{{MODULE_PASCAL}} in {{MODULE}} of {{PRODUCT_NAME}}</section></template>\n")
    write(os.path.join(root, "src", "features", "{{MODULE}}", "{{MODULE}}.test.ts"),
          "import { expect, it } from 'vitest';\nit('{{MODULE}}', () => expect(1).toBe(1));\n")
    return root


def build_fixture_overlay(root, delete=("src/features/health/health.test.ts",)):
    write(os.path.join(root, "overlay.json"), json.dumps({"delete": list(delete)}))
    write(os.path.join(root, "README.md"), "Describes the overlay. Never copied.\n")
    write(os.path.join(root, "vite.config.ts"), "// {{PRODUCT_NAME}}\nimport { defineConfig } from 'vite-plus';\nexport default defineConfig({});\n")
    write(os.path.join(root, "package.json"), '{\n  "name": "{{PRODUCT_SLUG}}-frontend",\n  "description": "{{PRODUCT_PITCH}}",\n  "overlay": true\n}\n')
    write(os.path.join(root, "src", "extra.test.ts"), "import { it } from 'vitest';\nit('x', () => {});\n")
    skill = os.path.join(root, ".claude", "skills", "overlay-skill")
    os.makedirs(skill)
    with open(os.path.join(skill, "SKILL.md"), "wb") as f:
        f.write(b"import { it } from 'vitest';\n{{PRODUCT_NAME}}\n")
    write(os.path.join(root, ".claude", "hooks", "check.ts"), "import { it } from 'vitest';\n")
    return root


class Result:
    def __init__(self, code, out, err):
        self.returncode, self.stdout, self.stderr = code, out, err


class ScriptTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.template = build_fixture_template(os.path.join(self.tmp.name, "fixture-template"))
        self.module_template = build_fixture_module_template(os.path.join(self.tmp.name, "fixture-module-template"))
        self.overlays = os.path.join(self.tmp.name, "fixture-overlays")
        self.repo = os.path.join(self.tmp.name, "sample-product")

    def run_main(self, extra=(), target=None, name="Sample Product", slug="sample-product", pitch="One line.", date="2026-12-18",
                 template=None, module_template=None, overlays=None, git_env=True):
        # The "=" form keeps a value that starts with a hyphen from being read as a flag.
        argv = [f"--name={name}", f"--slug={slug}", f"--pitch={pitch}", f"--target={target or self.repo}"]
        if date is not None:
            argv.append(f"--date={date}")
        extra = list(extra)
        while extra:
            flag = extra.pop(0)
            argv.append(f"{flag}={extra.pop(0)}" if flag == "--modules" else flag)
        out, err = io.StringIO(), io.StringIO()
        env = {**GIT_ENV, "HOME": self.tmp.name} if git_env else {}
        with mock.patch.object(new_repo, "TEMPLATE", template or self.template), \
                mock.patch.object(new_repo, "MODULE_TEMPLATE", module_template or self.module_template), \
                mock.patch.object(new_repo, "OVERLAYS", overlays or self.overlays), \
                mock.patch.dict(os.environ, env), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = new_repo.main(argv)
            except SystemExit as e:
                code = e.code
        return Result(code, out.getvalue(), err.getvalue())

    def build(self, extra=("--no-git",), **kwargs):
        r = self.run_main(extra, **kwargs)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def assert_refused(self, extra=(), part=None, target=None, **kwargs):
        target = target or os.path.join(self.tmp.name, "refused")
        r = self.run_main(extra, target=target, **kwargs)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertTrue(r.stderr.startswith("error: "), r.stderr)
        if part is not None:
            self.assertIn(part, r.stderr)
        self.assertFalse(os.path.exists(target), "a refused run writes nothing")
        return r

    def make_overlay(self, **kwargs):
        shutil.rmtree(os.path.join(self.overlays, new_repo.VITE_PLUS), ignore_errors=True)
        return build_fixture_overlay(os.path.join(self.overlays, new_repo.VITE_PLUS), **kwargs)


class HappyPathTest(ScriptTestCase):
    def test_replaces_tokens_in_names_and_text(self):
        r = self.build()
        self.assertEqual([f"Created {self.repo}", "Features: health", "Next: run the setup and check commands in .factory/recipe.yml"],
                         r.stdout.splitlines())
        self.assertEqual("# Sample Product\n\nOne line.\n\nCreated 2026-12-18 as sample-product.\n", read(self.repo, "README.md"))
        self.assertEqual("Notes for Sample Product\n", read(self.repo, "docs", "sample-product-notes.md"))
        self.assertEqual({"name": "sample-product-frontend", "description": "One line."}, json.loads(read(self.repo, "package.json")))
        for path in all_paths(self.repo):
            self.assertIsNone(TOKEN_RE.search(os.path.basename(path)) if ".claude/skills" not in path else None, path)

    def test_date_defaults_to_today(self):
        self.build(date=None)
        self.assertRegex(read(self.repo, "README.md"), r"Created \d{4}-\d{2}-\d{2} as")

    def test_binary_file_is_copied_unchanged_and_the_mode_is_kept(self):
        self.build()
        with open(os.path.join(self.repo, "logo.bin"), "rb") as f:
            self.assertEqual(b"\x89PNG\xff\xfe\x00{{PRODUCT_NAME}}\x80", f.read())
        self.assertTrue(os.stat(os.path.join(self.repo, "bin", "run.sh")).st_mode & stat.S_IXUSR)
        self.assertFalse(os.stat(os.path.join(self.repo, "README.md")).st_mode & stat.S_IXUSR)

    def test_build_and_cache_dirs_are_never_copied(self):
        self.build()
        names = {os.path.basename(p) for p in all_paths(self.repo)}
        for skipped in ("node_modules", "__pycache__", ".DS_Store", "x.pyc"):
            self.assertNotIn(skipped, names)

    def test_symlinks_are_copied_as_symlinks(self):
        os.symlink("README.md", os.path.join(self.template, "LINK.md"))
        os.symlink("../nowhere", os.path.join(self.template, "dangling"))
        self.build()
        link = os.path.join(self.repo, ".claude", "rules")
        self.assertEqual("../.ai/rules", os.readlink(link))
        self.assertEqual("# Rules for Sample Product\n", read(link, "structure.md"))
        self.assertEqual("README.md", os.readlink(os.path.join(self.repo, "LINK.md")))
        self.assertEqual("../nowhere", os.readlink(os.path.join(self.repo, "dangling")))

    def test_skill_files_are_copied_byte_for_byte_and_the_token_scan_skips_them(self):
        self.build()
        with open(os.path.join(self.repo, ".claude", "skills", "fixture-skill", "SKILL.md"), "rb") as f:
            self.assertEqual(SKILL_BYTES, f.read())

    def test_a_token_outside_the_skills_is_still_found(self):
        write(os.path.join(self.template, "src", "left.ts"), "export const x = '{{UNKNOWN_TOKEN}}';\n")
        r = self.assert_refused(part="src/left.ts", target=self.repo)
        self.assertIn("unreplaced", r.stderr)

    def test_a_token_in_a_file_name_is_found(self):
        write(os.path.join(self.template, "src", "{{UNKNOWN_TOKEN}}.ts"), "export {};\n")
        self.assert_refused(part="UNKNOWN_TOKEN", target=self.repo)

    def test_makes_the_first_commit_on_main_with_every_file(self):
        r = self.run_main(())
        self.assertEqual(0, r.returncode, r.stderr)

        def git(*args):
            return subprocess.run(["git", *args], cwd=self.repo, capture_output=True, text=True, check=True).stdout
        self.assertEqual("main\n", git("branch", "--show-current"))
        self.assertEqual("Create the Sample Product frontend repo from the Vue template\n", git("log", "--format=%s"))
        self.assertEqual("", git("status", "--porcelain"))
        listed = [p for p in git("ls-files").splitlines() if not os.path.islink(os.path.join(self.repo, p))]
        self.assertEqual(sorted(p.replace("{{PRODUCT_SLUG}}", "sample-product") for p in tracked_files(self.template)), sorted(listed))


class ModulesTest(ScriptTestCase):
    def test_conversion_table(self):
        table = (("Orders", "orders", "Orders"), ("SessionPacks", "session-packs", "SessionPacks"), ("Orders2", "orders2", "Orders2"),
                 ("APIKeys", "api-keys", "ApiKeys"), ("Order2Items", "order2-items", "Order2Items"), ("A", "a", "A"))
        for index, (raw, kebab, pascal) in enumerate(table):
            with self.subTest(raw):
                target = os.path.join(self.tmp.name, f"t{index}")
                r = self.run_main(["--modules", raw, "--no-git"], target=target)
                self.assertEqual(0, r.returncode, r.stderr)
                self.assertEqual(f"Features: health, {kebab}", r.stdout.splitlines()[1])
                folder = os.path.join(target, "src", "features", kebab)
                self.assertEqual(sorted([f"{pascal}Panel.vue", f"{kebab}.test.ts"]), sorted(os.listdir(folder)))
                self.assertIn(f"{pascal} in {kebab} of Sample Product", read(folder, f"{pascal}Panel.vue"))

    def test_several_modules_are_scaffolded_in_order(self):
        r = self.build(["--modules", "Clients, Packs ,SessionBookings", "--no-git"])
        self.assertEqual("Features: health, clients, packs, session-bookings", r.stdout.splitlines()[1])
        self.assertEqual(["clients", "health", "packs", "session-bookings"], sorted(os.listdir(os.path.join(self.repo, "src", "features"))))

    def test_without_modules_only_the_sample_feature_exists(self):
        self.build()
        self.assertEqual(["health"], os.listdir(os.path.join(self.repo, "src", "features")))

    def test_only_studly_case_is_accepted(self):
        bad = ("orders", "session-packs", "sessionPacks", "Session-Packs", "Session_Packs", "session packs", "Orders!", "2orders", "orders-",
               "-orders", "or--ders", "Ord ers", "orders,", ",orders", "Orders,,Billing", "../orders", "Orders/x", "\u00c9clair", "ORDERS-X", "")
        for raw in bad:
            with self.subTest(raw):
                self.assert_refused(["--modules", raw])

    def test_a_lowercase_name_next_to_a_good_one_is_refused_and_nothing_is_written(self):
        r = self.assert_refused(["--modules", "Orders,billing"], part="'billing'")
        self.assertIn("StudlyCase", r.stderr)

    def test_the_sample_feature_the_shared_names_and_every_folder_under_src_are_refused(self):
        refused = ("Health", "Api", "App", "Assets", "Components", "Composables", "Config", "Constants", "Features", "Lib", "Router", "Stores",
                   "Styles", "Test", "Tests", "Types", "Utils", "Views", "API", "APP")
        for raw in refused:
            with self.subTest(raw):
                r = self.assert_refused(["--modules", f"Orders,{raw}"])
                self.assertIn(repr(raw), r.stderr)
        # Not a fixed name: the fixture template has src/widgets/, so an import of the feature would read like the folder.
        r = self.assert_refused(["--modules", "Widgets"])
        self.assertIn("reserved for shared code", r.stderr)

    def test_a_new_folder_under_src_becomes_refused_without_a_change_of_the_script(self):
        self.build(["--modules", "Gadgets", "--no-git"])
        shutil.rmtree(self.repo)
        write(os.path.join(self.template, "src", "gadgets", "index.ts"), "export {};\n")
        self.assert_refused(["--modules", "Gadgets"], target=self.repo)

    def test_the_real_template_folders_are_refused(self):
        with mock.patch.object(new_repo, "TEMPLATE", REAL_TEMPLATE):
            refused = new_repo.refused_features()
        self.assertTrue(new_repo.SHARED_NAMES <= refused)
        src = os.path.join(REAL_TEMPLATE, "src")
        self.assertTrue(os.path.isdir(src), "template/src/ is missing")
        for folder in os.listdir(src):
            if os.path.isdir(os.path.join(src, folder)):
                self.assertIn(folder, refused)

    def test_duplicates_are_found_after_normalization(self):
        for raw in ("Orders,Orders", "APIKeys,ApiKeys", "SessionPacks,SessionPacks"):
            with self.subTest(raw):
                self.assert_refused(["--modules", raw], part="listed twice")

    def test_names_that_share_a_prefix_are_not_duplicates(self):
        self.build(["--modules", "Order,Orders,OrderItems", "--no-git"])


class InputTest(ScriptTestCase):
    def test_bad_input_exits_2_and_creates_nothing(self):
        cases = (
            ("slug upper case", {"slug": "Sample"}), ("slug space", {"slug": "Bad Slug"}), ("slug leading hyphen", {"slug": "-a"}),
            ("slug trailing hyphen", {"slug": "a-"}), ("slug double hyphen", {"slug": "a--b"}), ("slug underscore", {"slug": "a_b"}),
            ("slug empty", {"slug": ""}), ("slug newline", {"slug": "sample-product\n"}), ("slug too long", {"slug": "a" * 51}),
            ("name quote", {"name": 'Has "quote"'}), ("name backslash", {"name": "Back\\slash"}), ("name dollar", {"name": "Cost $5"}),
            ("name apostrophe", {"name": "Bob's Desk"}), ("name ampersand", {"name": "Desk & Co"}), ("name less-than", {"name": "A <b> tag"}),
            ("name newline", {"name": "Two\nLines"}), ("name empty", {"name": ""}), ("name blank", {"name": "   "}),
            ("name tab", {"name": "a\tb"}), ("name no-break space", {"name": "a\u00a0b"}), ("name double space", {"name": "Two  spaces"}),
            ("pitch newline", {"pitch": "one\ntwo"}), ("pitch empty", {"pitch": ""}), ("pitch token", {"pitch": "A {{FOO}} token"}),
            ("date word", {"date": "yesterday"}), ("date compact", {"date": "20261119"}), ("date month 13", {"date": "2026-13-01"}),
            ("date day 32", {"date": "2026-01-32"}), ("date newline", {"date": "2026-12-18\n"}), ("date empty", {"date": ""}),
        )
        for label, kwargs in cases:
            with self.subTest(label):
                self.assert_refused(**kwargs)

    def test_text_that_markdown_reads_as_markup_is_refused(self):
        for text in ("Book *any* coach", " Leading", "Trailing ", "- a list", "1. a list", "# a heading", "+ more", "snake_case", "`code`",
                     "One [link]", "A closing #", "> quote", "a | b", "a ~ b"):
            with self.subTest(text):
                self.assert_refused(part="--pitch", pitch=text)
                self.assert_refused(part="--name", name=text)

    def test_missing_required_argument_exits_2(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
            new_repo.main(["--name", "X", "--slug", "x"])
        self.assertEqual(2, cm.exception.code)

    def test_hostile_but_valid_name_and_pitch_are_escaped_in_json_and_written_verbatim_elsewhere(self):
        name = "Z\u00fcrich Caf\u00e9 (2026) / \u65e5\u672c\u8a9e"
        pitch = "He said \"hi\" & left; it's 50% off: $5 or $& (C:/x?y=1#z) @home! 100%"
        self.build(name=name, pitch=pitch)
        self.assertEqual({"name": "sample-product-frontend", "description": pitch}, json.loads(read(self.repo, "package.json")))
        self.assertIn(f"# {name}\n\n{pitch}\n", read(self.repo, "README.md"))
        self.assertIn(f"Notes for {name}", read(self.repo, "docs", "sample-product-notes.md"))

    def test_good_edge_input_is_accepted(self):
        for index, kwargs in enumerate(({"slug": "a"}, {"slug": "0-day"}, {"slug": "a1-b2-c3"}, {"slug": "a" * 50}, {"name": "Desk Co. (2026)"},
                                        {"pitch": "Says 'hi' and \"hi\" back."}, {"date": "2024-02-29"})):
            with self.subTest(kwargs):
                r = self.run_main(["--no-git"], target=os.path.join(self.tmp.name, f"good{index}"), **kwargs)
                self.assertEqual(0, r.returncode, r.stderr)

    def test_refuses_a_target_that_holds_files_or_is_a_file(self):
        write(os.path.join(self.repo, "keep.txt"), "mine")
        r = self.run_main()
        self.assertEqual(2, r.returncode)
        self.assertIn("refusing to write", r.stderr)
        self.assertEqual(["keep.txt"], os.listdir(self.repo))
        other = os.path.join(self.tmp.name, "afile")
        write(other, "a file")
        self.assertEqual(2, self.run_main(target=other).returncode)
        self.assertEqual("a file", read(other))

    def test_refuses_a_target_inside_a_folder_that_the_script_copies_from(self):
        self.make_overlay()
        link = os.path.join(self.tmp.name, "link-to-template")
        os.symlink(self.template, link)
        for source, target in ((self.template, os.path.join(self.template, "zz")),
                               (self.template, os.path.join(link, "zz")),
                               (self.module_template, os.path.join(self.module_template, "zz")),
                               (self.overlays, os.path.join(self.overlays, "zz"))):
            with self.subTest(target=target):
                before = tracked_files(source)
                self.assert_refused(part="copies from", target=target)
                self.assertEqual(before, tracked_files(source))

    def test_accepts_an_existing_empty_target_and_refuses_a_second_run(self):
        os.makedirs(self.repo)
        self.build(())
        before = read(self.repo, "README.md")
        self.assertEqual(2, self.run_main(()).returncode)
        self.assertEqual(before, read(self.repo, "README.md"))
        log = subprocess.run(["git", "log", "--format=%s"], cwd=self.repo, capture_output=True, text=True, env={**os.environ, **GIT_ENV})
        self.assertEqual(1, len(log.stdout.splitlines()))


class RollbackTest(ScriptTestCase):
    def assert_git_failure(self, **kwargs):
        with mock.patch.dict(GIT_ENV, {"GIT_AUTHOR_NAME": ""}):  # Git refuses to commit with an empty name
            r = self.run_main(**kwargs)
        self.assertEqual(1, r.returncode, r.stderr)
        self.assertEqual(1, len(r.stderr.splitlines()), r.stderr)
        self.assertTrue(r.stderr.startswith("error: git commit failed: "), r.stderr)

    def test_a_failed_commit_removes_what_the_run_wrote(self):
        self.assert_git_failure()
        self.assertFalse(os.path.exists(self.repo))

    def test_a_failed_run_removes_the_parent_folders_that_it_made(self):
        self.assert_git_failure(target=os.path.join(self.tmp.name, "new", "deeper", "repo"))
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "new")))

    def test_a_failed_commit_leaves_an_empty_target_as_it_was(self):
        os.makedirs(self.repo)
        before = os.stat(self.repo).st_ino
        self.assert_git_failure()
        self.assertEqual([], os.listdir(self.repo))
        self.assertEqual(before, os.stat(self.repo).st_ino, "the folder that existed is kept, not made again")

    def test_a_failed_run_on_a_symlinked_target_empties_the_folder_and_keeps_the_link(self):
        real = os.path.join(self.tmp.name, "real")
        os.makedirs(real)
        os.symlink(real, self.repo)
        self.assert_git_failure()
        self.assertEqual([], os.listdir(real))
        self.assertTrue(os.path.islink(self.repo))

    def test_a_failure_while_copying_a_module_removes_everything(self):
        real = new_repo.copy_tree
        calls = []

        def fail_on_the_second_module(source, target, tokens, *args, **kwargs):
            calls.append(source)
            if len(calls) == 3:
                raise OSError("disk full")
            return real(source, target, tokens, *args, **kwargs)
        with mock.patch.object(new_repo, "copy_tree", side_effect=fail_on_the_second_module):
            with self.assertRaises(OSError):
                self.run_main(["--modules", "Orders,Packs", "--no-git"])
        self.assertFalse(os.path.exists(self.repo))

    def test_a_leftover_token_removes_everything_and_the_next_run_works(self):
        write(os.path.join(self.template, "src", "left.ts"), "{{UNKNOWN_TOKEN}}")
        self.assertEqual(2, self.run_main().returncode)
        self.assertFalse(os.path.exists(self.repo))
        os.remove(os.path.join(self.template, "src", "left.ts"))
        self.build()

    def test_a_failed_overlay_removes_everything(self):
        self.make_overlay(delete=("src/not-there.ts",))
        self.assertEqual(2, self.run_main(["--vite-plus"]).returncode)
        self.assertFalse(os.path.exists(self.repo))


class ViteVitePlusOverlayTest(ScriptTestCase):
    """The mechanism of --vite-plus, with a fake overlay. The real overlays/vite-plus/ is written by a later step."""

    def test_without_the_overlay_folder_the_flag_exits_2_with_a_message(self):
        os.makedirs(self.overlays)
        r = self.assert_refused(["--vite-plus"], part="--vite-plus needs the folder")
        self.assertIn("overlays/vite-plus/", r.stderr)

    def test_a_folder_without_overlay_json_exits_2(self):
        os.makedirs(os.path.join(self.overlays, new_repo.VITE_PLUS))
        self.assert_refused(["--vite-plus"], part="overlay.json")

    def test_a_broken_overlay_json_exits_2(self):
        for text in ("{", "[]", '{"delete": "a"}', '{"delete": [1]}', '{"delete": [""]}'):
            with self.subTest(text):
                folder = self.make_overlay()
                write(os.path.join(folder, "overlay.json"), text)
                self.assert_refused(["--vite-plus"])

    def test_the_flag_is_off_by_default(self):
        self.make_overlay()
        self.build()
        self.assertTrue(os.path.isfile(os.path.join(self.repo, "src", "features", "health", "health.test.ts")))
        self.assertFalse(os.path.exists(os.path.join(self.repo, "vite.config.ts")))
        self.assertIn("from 'vitest'", read(self.repo, "src", "features", "health", "health.test.ts"))

    def test_listed_files_are_deleted_and_the_rest_is_copied_over_the_product(self):
        self.make_overlay()
        r = self.build(["--vite-plus", "--no-git"])
        self.assertEqual("Overlay: vite-plus", r.stdout.splitlines()[2])
        self.assertFalse(os.path.exists(os.path.join(self.repo, "src", "features", "health", "health.test.ts")))
        self.assertEqual("// Sample Product\nimport { defineConfig } from 'vite-plus';\nexport default defineConfig({});\n", read(self.repo, "vite.config.ts"))
        self.assertTrue(os.path.isfile(os.path.join(self.repo, "src", "extra.test.ts")))
        self.assertTrue(read(self.repo, "package.json").count("overlay"))

    def test_the_overlay_json_and_the_overlay_readme_are_not_copied(self):
        self.make_overlay()
        self.build(["--vite-plus", "--no-git"])
        self.assertFalse(os.path.exists(os.path.join(self.repo, "overlay.json")))
        self.assertEqual("# Sample Product\n\nOne line.\n\nCreated 2026-12-18 as sample-product.\n", read(self.repo, "README.md"))

    def test_json_values_of_the_overlay_are_escaped(self):
        self.make_overlay()
        pitch = 'He said "hi" & left; it\'s 50% off'
        self.build(["--vite-plus", "--no-git"], pitch=pitch)
        self.assertEqual({"name": "sample-product-frontend", "description": pitch, "overlay": True}, json.loads(read(self.repo, "package.json")))

    def test_vitest_becomes_vite_plus_test_only_as_an_exact_specifier_in_ts_files_outside_claude(self):
        self.make_overlay()
        write(os.path.join(self.template, "src", "specifiers.ts"), "\n".join([
            "import { it } from 'vitest';",
            'import { it as b } from "vitest";',
            "import type { Mock } from 'vitest';",
            "import 'vitest';",
            "export { expect } from 'vitest';",
            "const lazy = await import('vitest');",
            "import { defineConfig } from 'vitest/config';",
            "import { x } from 'my-vitest';",
            "import { y } from 'vitest-extra';",
            "const text = 'vitest';",
            "const list = ['vitest'];",
            "const made = Array.from('vitest');",
            "import { z } from 'vite-plus/test';",
            ""]))
        write(os.path.join(self.template, "src", "kept.mts"), "import { it } from 'vitest';\n")
        write(os.path.join(self.template, "src", "kept.vue"), "<script setup lang=\"ts\">import { it } from 'vitest';</script>\n")
        write(os.path.join(self.template, "src", "crlf.ts"), "import { it } from 'vitest';\r\nit('x', () => {});\r\n")
        self.build(["--vite-plus", "--modules", "Orders", "--no-git"])
        self.assertEqual("\n".join([
            "import { it } from 'vite-plus/test';",
            'import { it as b } from "vite-plus/test";',
            "import type { Mock } from 'vite-plus/test';",
            "import 'vite-plus/test';",
            "export { expect } from 'vite-plus/test';",
            "const lazy = await import('vite-plus/test');",
            "import { defineConfig } from 'vitest/config';",
            "import { x } from 'my-vitest';",
            "import { y } from 'vitest-extra';",
            "const text = 'vitest';",
            "const list = ['vitest'];",
            "const made = Array.from('vitest');",
            "import { z } from 'vite-plus/test';",
            ""]), read(self.repo, "src", "specifiers.ts"))
        self.assertIn("from 'vitest'", read(self.repo, "src", "kept.mts"))
        self.assertIn("from 'vitest'", read(self.repo, "src", "kept.vue"))
        with open(os.path.join(self.repo, "src", "crlf.ts"), "rb") as f:
            self.assertEqual(b"import { it } from 'vite-plus/test';\r\nit('x', () => {});\r\n", f.read())
        # The test of a module, the test of the overlay and the template's own tests are all rewritten.
        for rel in (("src", "features", "orders", "orders.test.ts"), ("src", "extra.test.ts")):
            self.assertIn("from 'vite-plus/test'", read(self.repo, *rel))
        self.assertNotIn("'vitest'", read(self.repo, "src", "features", "orders", "orders.test.ts"))

    def test_nothing_under_claude_is_rewritten_and_skill_files_stay_byte_for_byte(self):
        self.make_overlay()
        self.build(["--vite-plus", "--no-git"])
        self.assertEqual("import { it } from 'vitest';\n", read(self.repo, ".claude", "hooks", "check.ts"))
        with open(os.path.join(self.repo, ".claude", "skills", "overlay-skill", "SKILL.md"), "rb") as f:
            self.assertEqual(b"import { it } from 'vitest';\n{{PRODUCT_NAME}}\n", f.read())
        with open(os.path.join(self.repo, ".claude", "skills", "fixture-skill", "SKILL.md"), "rb") as f:
            self.assertEqual(SKILL_BYTES, f.read())

    def test_node_modules_and_git_are_not_touched_by_the_rewrite(self):
        self.make_overlay()
        self.build(["--vite-plus", "--no-git"])
        os.makedirs(os.path.join(self.repo, "node_modules", "p"))
        write(os.path.join(self.repo, "node_modules", "p", "i.ts"), "import { it } from 'vitest';\n")
        self.assertEqual([], new_repo.use_vite_plus_test(self.repo))

    def test_a_listed_file_that_the_product_lacks_exits_2(self):
        self.make_overlay(delete=("src/not-there.ts",))
        self.assert_refused(["--vite-plus"], part="src/not-there.ts")

    def test_a_delete_path_that_leaves_the_product_exits_2(self):
        for rel in ("../outside.txt", "/etc/hosts", "a//b", ".git/config", "src/../../x"):
            with self.subTest(rel):
                self.make_overlay(delete=(rel,))
                self.assert_refused(["--vite-plus"])

    def test_a_file_that_is_deleted_and_supplied_exits_2(self):
        self.make_overlay(delete=("vite.config.ts",))
        self.assert_refused(["--vite-plus"], part="also supplies")

    def test_a_token_that_the_overlay_leaves_exits_2(self):
        folder = self.make_overlay()
        write(os.path.join(folder, "src", "left.ts"), "{{UNKNOWN_TOKEN}}")
        self.assert_refused(["--vite-plus"], part="src/left.ts")

    def test_without_git_the_overlay_works_with_git_too(self):
        self.make_overlay()
        r = self.run_main(["--vite-plus"])
        self.assertEqual(0, r.returncode, r.stderr)
        status = subprocess.run(["git", "status", "--porcelain"], cwd=self.repo, capture_output=True, text=True, check=True).stdout
        self.assertEqual("", status)


class RealTemplateTest(unittest.TestCase):
    """The real template and module-template. These fail until the other builder has written them."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.target = os.path.join(cls.tmp.name, "sample-product")
        cls.name, cls.slug = "Sample Product", "sample-product"
        cls.pitch = "One line."
        cls.made = subprocess.run([sys.executable, SCRIPT, "--name", cls.name, "--slug", cls.slug, "--pitch", cls.pitch, "--target", cls.target,
                                  "--no-git", "--modules", "Clients,SessionPacks", "--date", "2026-12-18"],
                                 capture_output=True, text=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_01_the_script_runs_on_the_real_template(self):
        self.assertEqual(0, self.made.returncode, self.made.stderr)

    def test_every_template_file_is_copied_with_its_tokens_replaced_and_no_token_is_left(self):
        tokens = {"{{PRODUCT_NAME}}": self.name, "{{PRODUCT_SLUG}}": self.slug, "{{PRODUCT_PITCH}}": self.pitch, "{{DATE}}": "2026-12-18"}
        expected = {new_repo.substitute(rel, tokens) if not new_repo.is_skill_path(rel) else rel for rel in tracked_files(REAL_TEMPLATE)}
        for module in ("clients", "session-packs"):
            module_tokens = {**tokens, "{{MODULE}}": module, "{{MODULE_PASCAL}}": new_repo.to_pascal(module)}
            expected |= {new_repo.substitute(rel, module_tokens) for rel in tracked_files(REAL_MODULE_TEMPLATE)}
        self.assertEqual(sorted(expected), tracked_files(self.target))
        for rel in tracked_files(self.target):
            if not new_repo.is_skill_path(rel):
                self.assertIsNone(TOKEN_RE.search(rel + read(self.target, rel)), rel)

    def test_the_package_is_named_after_the_slug_and_every_json_file_stays_valid(self):
        package = json.loads(read(self.target, "package.json"))
        self.assertEqual("sample-product-frontend", package["name"])
        self.assertIs(True, package["private"])
        for rel in tracked_files(REAL_TEMPLATE):
            if rel.endswith(".json") and not new_repo.is_skill_path(rel):
                try:
                    json.loads(TOKEN_RE.sub("x", read(REAL_TEMPLATE, rel)))
                except ValueError:
                    continue  # JSON with comments or a lockfile of another shape: not judged
                json.loads(read(self.target, new_repo.substitute(rel, {"{{PRODUCT_SLUG}}": self.slug})))

    def test_no_token_of_the_name_or_the_pitch_is_in_a_ts_vue_html_or_css_file(self):
        for root in (REAL_TEMPLATE, REAL_MODULE_TEMPLATE):
            for rel in tracked_files(root):
                if rel.endswith((".ts", ".vue", ".html", ".css")) and not new_repo.is_skill_path(rel):
                    text = read(root, rel)
                    for token in ("{{PRODUCT_NAME}}", "{{PRODUCT_PITCH}}"):
                        self.assertNotIn(token, text, f"{rel}: a quote or a long line in the {token} value would break a check")

    def test_a_hostile_but_valid_name_and_pitch_reach_no_ts_vue_html_or_css_file_and_keep_json_valid(self):
        name = "Zq\u00fcrich Caf\u00e9 (2026) / \u65e5\u672c\u8a9e"
        pitch = "He said \"hi\" & left; it's 50% off: $5 or $& (C:/x?y=1#z) @home! 100%"
        target = os.path.join(self.tmp.name, "hostile")
        run = subprocess.run([sys.executable, SCRIPT, "--name", name, "--slug", "hostile-one", "--pitch", pitch, "--target", target,
                              "--no-git", "--modules", "Clients"], capture_output=True, text=True)
        self.assertEqual(0, run.returncode, run.stderr)
        for path, text in file_texts(target):
            rel = os.path.relpath(path, target)
            if new_repo.is_skill_path(rel):
                continue
            if rel.endswith((".ts", ".vue", ".html", ".css")):
                self.assertNotIn(name, text, rel)
                self.assertNotIn(pitch, text, rel)
            if rel == "package.json":
                json.loads(text)

    def test_the_skill_copies_of_a_generated_product_match_the_manifest(self):
        with open(os.path.join(REPO, "scripts", "skills-manifest.json"), encoding="utf-8") as f:
            files = json.load(f)["files"]
        skills = os.path.join(self.target, ".claude", "skills")
        found = {}
        for rel in tracked_files(skills):
            with open(os.path.join(skills, rel), "rb") as f:
                found[rel.replace(os.sep, "/")] = hashlib.sha256(f.read()).hexdigest()
        self.assertEqual(files, found)

    def test_a_product_has_no_license_file_and_no_github_folder_comes_from_the_root(self):
        self.assertFalse(os.path.exists(os.path.join(self.target, "LICENSE")))
        self.assertFalse(os.path.exists(os.path.join(REPO, ".github")), "the repository root has no .github/")

    def test_only_env_example_is_an_env_file(self):
        for root in (REAL_TEMPLATE, self.target):
            self.assertLessEqual({os.path.basename(rel) for rel in tracked_files(root) if os.path.basename(rel).startswith(".env")}, {".env.example"})

    def test_a_product_has_no_em_dash_no_banned_word_and_no_machine_path(self):
        for path, text in file_texts(self.target):
            rel = os.path.relpath(path, self.target)
            self.assertNotIn(EM_DASH, text, rel)
            self.assertIsNone(BANNED_WORD_RE.search(text), rel)
            self.assertIsNone(PRIVATE_PATH_RE.search(text), rel)

    def test_the_acceptance_commands_of_the_issue(self):
        spt = os.path.join(self.tmp.name, "spt")
        env = {**os.environ, **GIT_ENV, "HOME": self.tmp.name}
        made = subprocess.run([sys.executable, SCRIPT, "--name", "Session Pack Tracker", "--slug", "session-pack-tracker",
                               "--pitch", "Track client session packs.", "--target", spt, "--modules", "Clients,Packs,Bookings",
                               "--date", "2026-12-18"], capture_output=True, text=True, env=env)
        self.assertEqual(0, made.returncode, made.stderr)
        # The issue says three folders. The sample feature health sits in src/features too, so a listing shows four.
        self.assertEqual(["bookings", "clients", "health", "packs"], sorted(os.listdir(os.path.join(spt, "src", "features"))))
        tokens = subprocess.run(["grep", "-rn", "--exclude-dir=.git", "{{[A-Z]", spt], capture_output=True, text=True)
        self.assertEqual((1, ""), (tokens.returncode, tokens.stdout))
        dash = subprocess.run(["grep", "-rn", "--exclude-dir=.git", EM_DASH, spt], capture_output=True, text=True)
        self.assertEqual((1, ""), (dash.returncode, dash.stdout))
        for kwargs in ({"--slug": "Bad Slug"}, {"--modules": "clients"}, {"--modules": "Clients,packs"}):
            args = {"--name": "Session Pack Tracker", "--slug": "session-pack-tracker", "--pitch": "Track client session packs.",
                    "--target": os.path.join(self.tmp.name, "bad"), "--date": "2026-12-18", **kwargs}
            bad = subprocess.run([sys.executable, SCRIPT, *(a for kv in args.items() for a in kv)], capture_output=True, text=True, env=env)
            self.assertEqual(2, bad.returncode, kwargs)
            self.assertFalse(os.path.exists(args["--target"]))

    def test_the_vite_plus_flag_exits_2_when_the_template_has_no_overlay_yet(self):
        if os.path.isdir(os.path.join(REPO, "overlays", "vite-plus")):
            self.skipTest("overlays/vite-plus exists; the gate run covers it")
        bad = subprocess.run([sys.executable, SCRIPT, "--name", "X", "--slug", "x", "--pitch", "One line.", "--target",
                              os.path.join(self.tmp.name, "vp"), "--vite-plus"], capture_output=True, text=True)
        self.assertEqual(2, bad.returncode)
        self.assertIn("overlays/vite-plus/", bad.stderr)


class RepositoryTextTest(unittest.TestCase):
    """Rules about every file of this repository, the skill copies included: the issue greps the whole repository."""

    def files(self):
        listed = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=REPO, capture_output=True, text=True, check=True)
        for rel in listed.stdout.splitlines():
            if os.path.isfile(os.path.join(REPO, rel)) and not os.path.islink(os.path.join(REPO, rel)):
                try:
                    yield rel, read(REPO, rel)
                except UnicodeDecodeError:
                    continue

    def test_no_em_dash_no_banned_word_and_no_path_of_a_developer_machine(self):
        count = 0
        for rel, text in self.files():
            count += 1
            self.assertNotIn(EM_DASH, text, rel)
            self.assertIsNone(BANNED_WORD_RE.search(text), rel)
            self.assertIsNone(PRIVATE_PATH_RE.search(text), rel)
        self.assertGreater(count, 30)

    def test_no_github_folder_at_the_root(self):
        self.assertFalse(os.path.exists(os.path.join(REPO, ".github")))

    def test_the_repository_is_under_the_mit_license(self):
        self.assertTrue(read(REPO, "LICENSE").startswith("MIT License\n\nCopyright (c) 2026 Davor Minchorov\n"))


class PinsTest(unittest.TestCase):
    """Pin policy of the template: vue-tsc does not run on TypeScript 7, so those versions are exact and move by hand."""
    EXACT = re.compile(r"\d+\.\d+\.\d+")
    CARET = re.compile(r"\^\d+\.\d+\.\d+")

    @staticmethod
    def deps(package):
        return {**package.get("dependencies", {}), **package.get("devDependencies", {})}

    def test_the_isolated_package_pins_typescript_6_0_3_and_a_3_4_vue_tsc(self):
        package = json.loads(read(REAL_TEMPLATE, "tools", "vue-tsc", "package.json"))
        deps = self.deps(package)
        self.assertEqual("6.0.3", deps.get("typescript"))
        self.assertRegex(deps.get("vue-tsc", ""), r"^3\.4\.\d+$")
        for name, version in deps.items():
            if name not in ("typescript", "vue-tsc"):
                self.assertRegex(version, self.CARET, name)

    def test_the_root_has_an_exact_typescript_7_and_no_vue_tsc(self):
        deps = self.deps(json.loads(read(REAL_TEMPLATE, "package.json")))
        self.assertRegex(deps.get("typescript", ""), r"^7\.\d+\.\d+$")
        self.assertNotIn("vue-tsc", deps)

    def test_package_manager_is_one_exact_pnpm_12(self):
        self.assertRegex(json.loads(read(REAL_TEMPLATE, "package.json")).get("packageManager", ""), r"^pnpm@12\.\d+\.\d+(?:\+sha\d+\.[0-9a-f]+)?$")

    def test_every_other_dependency_has_a_caret_range(self):
        deps = self.deps(json.loads(read(REAL_TEMPLATE, "package.json")))
        self.assertGreater(len(deps), 5)
        for name, version in deps.items():
            if name == "typescript":
                self.assertRegex(version, self.EXACT, name)
            else:
                self.assertRegex(version, self.CARET, name)

    def test_the_lockfile_exists_and_no_override_points_vue_tsc_at_another_typescript(self):
        self.assertTrue(os.path.isfile(os.path.join(REAL_TEMPLATE, "pnpm-lock.yaml")))
        for rel in ("package.json", "pnpm-workspace.yaml"):
            path = os.path.join(REAL_TEMPLATE, rel)
            if os.path.isfile(path):
                self.assertNotIn("vue-tsc>typescript", read(path), rel)


if __name__ == "__main__":
    unittest.main()
