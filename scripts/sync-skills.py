#!/usr/bin/env python3
"""Keep the Kanon skills in template/.claude/skills/ in line with one pinned commit of codysseydev/codyssey-skills.

Every skill file is a byte-for-byte copy. scripts/skills-manifest.json records the pinned commit and the sha256 of
every file. playbooks/scripts/stack-sets.json at the pinned commit says what is copied: the skill folders of its `vue`
entry (`skills` and `siblings`), without the test files and fixtures of its `exclude` entry. Bytes are read from git
objects, so a dirty checkout never leaks in.

    python3 scripts/sync-skills.py                   restore every copy from the pinned commit
    python3 scripts/sync-skills.py --check           offline: copies match the manifest, no extra files
    python3 scripts/sync-skills.py --update          move the pin to the newest main, rewrite copies and manifest
    python3 scripts/sync-skills.py --update --ref <rev>   move the pin to <rev> instead

Source, first match wins: --skills <dir>, then KANON_SKILLS_DIR (both: a git checkout of the source repository), then a
shallow fetch into .cache/codyssey-skills (needs network). With a checkout, --check also compares every copy with its
source at the pinned commit. Pin only a commit that is on main of the source repository.

This script stays at the template root: scripts/ of a generated product holds TypeScript only (TSTOOL-008)."""
import argparse, hashlib, json, os, subprocess, sys

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
MANIFEST = os.path.join(REPO, "scripts", "skills-manifest.json")
SKILLS = os.path.join(REPO, "template", ".claude", "skills")
CACHE = os.path.join(REPO, ".cache", "codyssey-skills")
STACK_SETS = "playbooks/scripts/stack-sets.json"
SOURCE_URL = "https://github.com/codysseydev/codyssey-skills"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True).stdout


def has_commit(repo, commit):
    return os.path.isdir(repo) and subprocess.run(
        ["git", "cat-file", "-e", commit + "^{commit}"], cwd=repo, capture_output=True).returncode == 0


def load_manifest(path=MANIFEST):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


def on_disk(skills_dir):
    found = []
    for root, _, names in os.walk(skills_dir):
        found += [os.path.relpath(os.path.join(root, n), skills_dir).replace(os.sep, "/") for n in names if n != ".DS_Store"]
    return sorted(found)


def skill_folders(sets, where):
    """The folders of the `vue` entry, each once, as install.mjs installs them. Raises ValueError for a bad entry."""
    stacks = sets.get("stacks") if isinstance(sets, dict) else None
    entry = stacks.get("vue") if isinstance(stacks, dict) else None
    if not isinstance(entry, dict):
        raise ValueError(f"{where}: no `vue` entry under `stacks`")
    if "extends" in entry:
        raise ValueError(f"{where}: the `vue` entry uses `extends`, which sync-skills.py does not read")
    lists = [entry.get("skills", []), entry.get("siblings", [])]
    if not all(isinstance(names, list) and all(isinstance(n, str) and n for n in names) for names in lists) or not any(lists):
        raise ValueError(f"{where}: `skills` and `siblings` of the `vue` entry must be lists of folder names, not both empty")
    return list(dict.fromkeys(lists[0] + lists[1]))


def source_files(repo, commit):
    """{path under .claude/skills/: bytes} of the `vue` skills at `commit`. Raises ValueError for a bad entry or an empty folder."""
    where = f"{STACK_SETS} at {commit[:12]}"
    sets = json.loads(git("show", f"{commit}:{STACK_SETS}", cwd=repo))
    folders = skill_folders(sets, where)
    exclude = sets.get("exclude", {})
    dirs, suffixes = set(exclude.get("dirs", [])), tuple(exclude.get("suffixes", []))
    files = {}
    for folder in folders:
        listed = git("ls-tree", "-r", "-z", "--name-only", commit, f"kanon/{folder}/", cwd=repo).decode().split("\0")
        names = [p[len("kanon/"):] for p in listed if p]
        if not names:
            raise ValueError(f"skill {folder}: no files at kanon/{folder}/ at {commit[:12]}")
        for name in names:
            if not (dirs & set(name.split("/")[1:-1]) or name.endswith(suffixes)):
                files[name] = git("show", f"{commit}:kanon/{name}", cwd=repo)
    return files


def check(skills_dir=SKILLS, manifest=None):
    """Offline, no git. Returns the problems: a copy that is missing or differs, a file that is not listed."""
    files = (load_manifest() if manifest is None else manifest)["files"]
    present = on_disk(skills_dir)
    problems = [f"{n}: missing" for n in files if n not in present]
    problems += [f"{n}: differs from the manifest sha256" for n, digest in files.items()
                 if n in present and sha256(read_bytes(os.path.join(skills_dir, n))) != digest]
    return problems + [f"{n}: in .claude/skills/ but not in the manifest" for n in present if n not in files]


def source_problems(repo, manifest=None):
    """Compares the manifest with the skill folders at the pinned commit."""
    doc = load_manifest() if manifest is None else manifest
    commit = doc["source"]["commit"]
    want = {n: sha256(data) for n, data in source_files(repo, commit).items()}
    have = doc["files"]
    return [f"{n}: manifest and source differ at {commit[:12]}" for n in sorted(set(want) | set(have)) if want.get(n) != have.get(n)]


def sync(repo, commit, skills_dir=SKILLS, manifest_path=MANIFEST, update=False):
    """Writes the copies from `commit`. Without `update` the manifest is only read and has to match. Returns the problems."""
    doc = load_manifest(manifest_path)
    files = source_files(repo, commit)
    if not update:
        problems = source_problems(repo, doc)
        if problems:
            return problems
    for name, data in files.items():
        target = os.path.join(skills_dir, name)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as f:
            f.write(data)
    for name in set(on_disk(skills_dir)) - set(files):
        # Only a file that an earlier sync wrote is deleted. Any other extra file is reported by the check below.
        if name in doc.get("files", {}):
            os.remove(os.path.join(skills_dir, name))
    if update:
        doc["source"]["commit"] = commit
        doc["files"] = {n: sha256(files[n]) for n in sorted(files)}
        with open(manifest_path, "w", encoding="utf-8", newline="") as f:
            f.write(json.dumps(doc, indent=2) + "\n")
    return check(skills_dir, doc)


def fetch(ref):
    """Shallow-fetches `ref` (a branch or a full sha) into the cache. Returns the commit sha."""
    if not os.path.isdir(os.path.join(CACHE, ".git")):
        os.makedirs(CACHE, exist_ok=True)
        git("init", "--quiet", cwd=CACHE)
    git("fetch", "--quiet", "--depth", "1", SOURCE_URL, ref, cwd=CACHE)
    return git("rev-parse", "FETCH_HEAD^{commit}", cwd=CACHE).decode().strip()


def run(args):
    pin = load_manifest()["source"]["commit"]
    given = args.skills or os.environ.get("KANON_SKILLS_DIR")
    repo = os.path.abspath(given) if given else CACHE
    if given and not args.update and not has_commit(repo, pin):
        return [f"{repo} is not a git checkout that has the pinned commit {pin}"]
    if args.check:
        return check() + (source_problems(repo) if given else [])
    if args.update:
        commit = git("rev-parse", "--verify", (args.ref or "HEAD") + "^{commit}", cwd=repo).decode().strip() if given else fetch(args.ref or "main")
    else:
        commit = pin
        if not given and not has_commit(CACHE, pin):
            fetch(pin)
    return sync(repo, commit, update=args.update)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="write nothing, exit 1 when a copy drifted")
    mode.add_argument("--update", action="store_true", help="move the pin, rewrite copies and manifest")
    ap.add_argument("--ref", help="with --update: the revision to pin; default main, or HEAD of the checkout")
    ap.add_argument("--skills", help="path to a git checkout of the source repository")
    args = ap.parse_args(argv)
    if args.ref and not args.update:
        ap.error("--ref needs --update")
    try:
        problems = run(args)
    except subprocess.CalledProcessError as e:
        problems = [f"git {' '.join(e.cmd[1:])} failed: {e.stderr.decode('utf-8', 'replace').strip()}"]
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    if problems:
        print("\n".join(["The skill copies are not in line with the pin. Run: python3 scripts/sync-skills.py", *problems]), file=sys.stderr)
        return 1
    doc = load_manifest()
    print(f"{len(doc['files'])} skill files in line with {doc['source']['repository']} at {doc['source']['commit'][:12]}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
