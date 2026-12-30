"""The Kanon skill copies match the manifest and the pinned commit, and the guard test matches the guard rows.

The comparison with the source reads the commit from KANON_SKILLS_DIR, or without it from a shallow fetch into
.cache/codyssey-skills. It is skipped only when the source repository cannot be reached."""
import hashlib, importlib.util, json, os, re, shutil, subprocess, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import git_settings  # turns off the background maintenance of Git

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPT = os.path.join(REPO, "scripts", "sync-skills.py")
GUARD_ROWS = os.path.join("vue-kanon", "references", "guard-rows.md")
GUARD_TEST = os.path.join(REPO, "template", "test", "architectureRules.test.ts")
ROW_IDS = ["VSEC-xxx-v-html", "VSFC-029", "VSFC-030", "VSFC-005", "VTOOL-003", "VTOOL-011", "VUI-023", "VUI-020"]

spec = importlib.util.spec_from_file_location("sync_skills", SCRIPT)
sync_skills = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync_skills)


def delete_once(text, pattern, replacement, flags=0):
    """One substitution, and it has to match: a change of the wording in guard-rows.md must fail this test, not pass quietly."""
    result, count = re.subn(pattern, lambda _: replacement, text, flags=flags)
    if count != 1:
        raise AssertionError(f"{count} matches, one expected, for {pattern!r}")
    return result


def guard_test_from(markdown):
    """The guard test as guard-rows.md says to build it: the `ts` blocks in order with an empty line between them
    (the rule of node-template), minus the documented deletions from the first block. guard-rows.md: "The rows of this
    pack do not use SOURCE, importOf and moduleOf. Delete the three from the project's copy, and posix from the import"."""
    blocks = re.findall(r"^```ts\n(.*?)^```", markdown, re.S | re.M)
    helper = blocks[0]
    helper = delete_once(helper, r"import \{ join, posix \} from 'node:path';", "import { join } from 'node:path';")
    helper = delete_once(helper, r"^const SOURCE = \[[^\n]*\];\n", "", re.M)
    helper = delete_once(helper, r"^/\*\* Matches a specifier after .*?\*/\nconst importOf = .*?^  \);\n\n", "", re.S | re.M)
    helper = delete_once(helper, r"^/\*\* The module a specifier points into.*?\*/\nfunction moduleOf\(.*?^}\n\n", "", re.S | re.M)
    return "\n".join([helper, *blocks[1:]])


class SkillsDriftTest(unittest.TestCase):
    def test_the_vue_set_is_shipped_without_tests(self):
        doc = sync_skills.load_manifest()
        self.assertEqual("67b81df4baf32deea8b9996e74ad71e42f963d2c", doc["source"]["commit"])
        for name in doc["files"]:
            self.assertFalse(name.endswith(".test.mjs") or "/fixtures/" in name or "/tests/" in name, name)

    def test_the_copies_match_the_manifest_offline(self):
        with tempfile.TemporaryDirectory() as empty:
            env = {k: v for k, v in os.environ.items() if k != "KANON_SKILLS_DIR"}
            run = subprocess.run([sys.executable, SCRIPT, "--check"], capture_output=True, text=True, env={**env, "PATH": empty})
        self.assertEqual(0, run.returncode, run.stdout + run.stderr)

    def test_the_manifest_matches_the_source_at_the_pinned_commit(self):
        commit = sync_skills.load_manifest()["source"]["commit"]
        repo = os.environ.get("KANON_SKILLS_DIR") or sync_skills.CACHE
        if not os.environ.get("KANON_SKILLS_DIR") and not sync_skills.has_commit(repo, commit):
            try:
                sync_skills.fetch(commit)
            except subprocess.CalledProcessError:
                if subprocess.run(["git", "ls-remote", sync_skills.SOURCE_URL, "HEAD"], capture_output=True).returncode != 0:
                    self.skipTest(f"{sync_skills.SOURCE_URL} cannot be reached")
                raise
        self.assertTrue(sync_skills.has_commit(repo, commit), f"{repo} does not have the pinned commit {commit}")
        self.assertEqual([], sync_skills.source_problems(repo))

    def test_one_changed_byte_in_a_copy_makes_the_check_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "template"))
            shutil.copytree(os.path.join(REPO, "scripts"), os.path.join(tmp, "scripts"))
            shutil.copytree(os.path.join(REPO, "template", ".claude"), os.path.join(tmp, "template", ".claude"))
            check = [sys.executable, os.path.join(tmp, "scripts", "sync-skills.py"), "--check"]
            env = {k: v for k, v in os.environ.items() if k != "KANON_SKILLS_DIR"}
            self.assertEqual(0, subprocess.run(check, capture_output=True, text=True, env=env).returncode)
            copy = os.path.join(tmp, "template", ".claude", "skills", GUARD_ROWS)
            with open(copy, "rb") as f:
                data = bytearray(f.read())
            data[100] ^= 0x01
            with open(copy, "wb") as f:
                f.write(data)
            run = subprocess.run(check, capture_output=True, text=True, env=env)
            self.assertEqual(1, run.returncode, run.stdout)
            self.assertIn("vue-kanon/references/guard-rows.md: differs from the manifest sha256", run.stderr)

    def test_one_changed_byte_in_the_copy_of_a_generated_product_is_found(self):
        spec_new = importlib.util.spec_from_file_location("new_repo", os.path.join(REPO, "scripts", "new-repo.py"))
        new_repo = importlib.util.module_from_spec(spec_new)
        spec_new.loader.exec_module(new_repo)
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "p")
            made = subprocess.run([sys.executable, os.path.join(REPO, "scripts", "new-repo.py"), "--name", "Sample Product", "--slug", "sample-product",
                                   "--pitch", "One line.", "--target", target, "--no-git"], capture_output=True, text=True)
            self.assertEqual(0, made.returncode, made.stderr)
            skills = os.path.join(target, ".claude", "skills")
            self.assertEqual([], sync_skills.check(skills))
            copy = os.path.join(skills, "core-kanon", "SKILL.md")
            with open(copy, "rb") as f:
                data = bytearray(f.read())
            data[-2] ^= 0x01
            with open(copy, "wb") as f:
                f.write(data)
            self.assertEqual(["core-kanon/SKILL.md: differs from the manifest sha256"], sync_skills.check(skills))

    def test_the_copy_of_guard_rows_is_the_file_the_manifest_hashes(self):
        with open(os.path.join(sync_skills.SKILLS, GUARD_ROWS), "rb") as f:
            self.assertEqual(sync_skills.load_manifest()["files"]["vue-kanon/references/guard-rows.md"], hashlib.sha256(f.read()).hexdigest())

    def test_the_guard_test_is_built_from_the_ts_blocks_of_guard_rows(self):
        with open(os.path.join(sync_skills.SKILLS, GUARD_ROWS), encoding="utf-8", newline="") as f:
            expected = guard_test_from(f.read())
        for row_id in ROW_IDS:
            self.assertIn(f"id: '{row_id}'", expected)
        self.assertEqual(ROW_IDS, re.findall(r"^  id: '([^']+)',$", expected, re.M))
        self.assertNotIn("posix", expected)
        self.assertNotIn("SOURCE", expected)
        self.assertNotIn("importOf", expected)
        self.assertNotIn("moduleOf", expected)
        self.assertTrue(os.path.isfile(GUARD_TEST), "template/test/architectureRules.test.ts is missing")
        with open(GUARD_TEST, "rb") as f:
            actual = f.read()
        if actual != expected.encode("utf-8"):
            at = next((i for i, (a, b) in enumerate(zip(actual, expected.encode("utf-8"))) if a != b), min(len(actual), len(expected)))
            self.fail(f"template/test/architectureRules.test.ts differs from the rebuild at byte {at}: "
                      f"file has {actual[at:at + 80]!r}, rebuild has {expected.encode('utf-8')[at:at + 80]!r}")

    def test_the_rebuild_fails_loudly_when_the_wording_of_a_deletion_changes(self):
        with open(os.path.join(sync_skills.SKILLS, GUARD_ROWS), encoding="utf-8", newline="") as f:
            text = f.read()
        with self.assertRaises(AssertionError):
            guard_test_from(text.replace("const SOURCE =", "const SOURCES ="))


class SyncTest(unittest.TestCase):
    """Runs the script's functions against a fake source repository."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src, self.skills, self.manifest = (os.path.join(tmp.name, n) for n in ("src", "skills", "manifest.json"))
        self.write_sets({"skills": ["a"]})
        self.write(self.src, "kanon/a/SKILL.md", "# A\r\n")
        self.write(self.src, "kanon/a/references/old.md", "old\n")
        self.write(self.src, "kanon/a/x.test.mjs", "test\n")
        self.write(self.src, "kanon/a/fixtures/f.md", "fixture\n")
        self.write(self.src, "kanon/b/SKILL.md", "not in the set\n")
        self.git("init", "--quiet")
        self.first = self.commit()
        with open(self.manifest, "w", encoding="utf-8") as f:
            json.dump({"source": {"repository": "o/r", "commit": ""}, "files": {}}, f)
        self.assertEqual([], self.sync(self.first, update=True))

    def write(self, root, name, text):
        path = os.path.join(root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)

    def write_sets(self, vue):
        stacks = {} if vue is None else {"vue": vue}
        self.write(self.src, sync_skills.STACK_SETS, json.dumps({"exclude": {"dirs": ["fixtures"], "suffixes": [".test.mjs"]}, "stacks": stacks}))

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.test", "-c", "commit.gpgsign=false",
                               "-c", "core.autocrlf=false", *args], cwd=self.src, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "--quiet", "-m", "x")
        return self.git("rev-parse", "HEAD")

    def sync(self, commit, update=False):
        return sync_skills.sync(self.src, commit, self.skills, self.manifest, update)

    def check(self):
        return sync_skills.check(self.skills, sync_skills.load_manifest(self.manifest))

    def test_copies_bytes_and_leaves_tests_and_other_skills_out(self):
        self.assertEqual(["a/SKILL.md", "a/references/old.md"], sync_skills.on_disk(self.skills))
        self.assertEqual(b"# A\r\n", sync_skills.read_bytes(os.path.join(self.skills, "a", "SKILL.md")))

    def test_reports_a_changed_a_missing_and_an_extra_file_and_restores_the_copies(self):
        self.write(self.skills, "a/SKILL.md", "edited")
        os.remove(os.path.join(self.skills, "a/references/old.md"))
        self.write(self.skills, "a/extra.md", "mine")
        self.assertEqual(["a/references/old.md: missing", "a/SKILL.md: differs from the manifest sha256",
                          "a/extra.md: in .claude/skills/ but not in the manifest"], self.check())
        self.assertEqual(["a/extra.md: in .claude/skills/ but not in the manifest"], self.sync(self.first))

    def test_an_update_follows_a_moved_file(self):
        os.remove(os.path.join(self.src, "kanon/a/references/old.md"))
        self.write(self.src, "kanon/a/references/new.md", "new\n")
        second = self.commit()
        self.assertNotEqual([], sync_skills.source_problems(self.src, {**sync_skills.load_manifest(self.manifest), "source": {"commit": second}}))
        self.assertEqual([], self.sync(second, update=True))
        self.assertEqual(["a/SKILL.md", "a/references/new.md"], sync_skills.on_disk(self.skills))
        self.assertEqual(second, sync_skills.load_manifest(self.manifest)["source"]["commit"])

    def test_an_update_follows_the_vue_entry_when_it_gains_or_loses_a_skill(self):
        self.write_sets({"skills": ["a"], "siblings": ["b", "a"]})
        gained = self.commit()
        stale = {**sync_skills.load_manifest(self.manifest), "source": {"commit": gained}}
        self.assertEqual([f"b/SKILL.md: manifest and source differ at {gained[:12]}"], sync_skills.source_problems(self.src, stale))
        self.assertEqual([], self.sync(gained, update=True))
        self.assertEqual(["a/SKILL.md", "a/references/old.md", "b/SKILL.md"], sync_skills.on_disk(self.skills))
        self.write_sets({"siblings": ["b"]})
        self.assertEqual([], self.sync(self.commit(), update=True))
        self.assertEqual(["b/SKILL.md"], sync_skills.on_disk(self.skills))
        self.assertEqual(["b/SKILL.md"], list(sync_skills.load_manifest(self.manifest)["files"]))

    def test_a_missing_or_malformed_vue_entry_is_one_line_and_writes_nothing(self):
        repo = os.path.join(os.path.dirname(self.src), "repo")
        script = os.path.join(repo, "scripts", "sync-skills.py")
        os.makedirs(os.path.dirname(script))
        shutil.copy(SCRIPT, script)
        manifest = os.path.join(repo, "scripts", "skills-manifest.json")
        shutil.copy(self.manifest, manifest)
        before = sync_skills.read_bytes(manifest)
        cases = [(None, "no `vue` entry"), ([], "no `vue` entry"), ({}, "must be lists"), ({"skills": "a"}, "must be lists"),
                 ({"skills": ["a"], "siblings": [1]}, "must be lists"), ({"extends": "x", "skills": ["a"]}, "uses `extends`")]
        for vue, message in cases:
            with self.subTest(vue=vue):
                self.write_sets(vue)
                commit = self.commit()
                run = subprocess.run([sys.executable, script, "--update", "--skills", self.src, "--ref", commit], capture_output=True, text=True)
                self.assertEqual(1, run.returncode, run.stdout)
                self.assertEqual(1, len(run.stderr.splitlines()), run.stderr)
                self.assertIn(message, run.stderr)
                self.assertEqual(before, sync_skills.read_bytes(manifest))
                self.assertFalse(os.path.exists(os.path.join(repo, "template")))


if __name__ == "__main__":
    unittest.main()
