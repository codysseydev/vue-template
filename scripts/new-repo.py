#!/usr/bin/env python3
"""Create a product frontend repository from the Vue template.

Usage: python3 scripts/new-repo.py --name "Sample Product" --slug sample-product \\
           --pitch "One line." --target <dir> [--modules Orders,SessionPacks] \\
           [--date YYYY-MM-DD] [--vite-plus] [--no-git]
Exit code: 2 on bad input or a leftover token, 1 when a git command fails, otherwise 0. A run that fails removes
what it wrote."""
import argparse, datetime, json, os, re, shutil, subprocess, sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TEMPLATE = os.path.join(REPO, "template")
MODULE_TEMPLATE = os.path.join(REPO, "module-template")
OVERLAYS = os.path.join(REPO, "overlays")
VITE_PLUS = "vite-plus"

TOKEN_RE = re.compile(r"\{\{[A-Z][A-Z0-9_]*\}\}")
# Used with fullmatch: "$" also matches before a newline at the end.
SLUG_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}", re.ASCII)
STUDLY_RE = re.compile(r"[A-Z][A-Za-z0-9]*")
# The package is named <slug>-frontend, and npm accepts longer names.
MAX_SLUG = 50
BAD_NAME_CHARS = '"\'$&'
# The name and the pitch land in Markdown files. The formatter rewrites text that reads as markup, and then the
# format check of the new repository fails.
MARKDOWN_CHARS = "*_`\\[]{}<>|~"
MARKDOWN_START_RE = re.compile(r"[^\w\"'(]|\d+[.)](?: |$)")
# Compared after normalization to kebab-case. The sample feature is already in the template.
SAMPLE_FEATURE = "health"
# Folder names of shared code. Every folder directly under template/src/ is refused too (see refused_features).
SHARED_NAMES = {"api", "app", "assets", "components", "composables", "config", "constants", "features", "lib",
                "router", "stores", "styles", "test", "tests", "types", "utils", "views"}
# Never copied from the template, the overlay or the module scaffold.
SKIP_NAMES = {"node_modules", "__pycache__", ".DS_Store"}
JSON_SUFFIXES = (".json", ".jsonc")
SKILLS_DIR = ".claude/skills"
# Files at the root of an overlay that describe the overlay and stay in this repository. The overlay README would
# otherwise replace the product README.
OVERLAY_META_FILES = {"README.md", "overlay.json"}
# An exact module specifier 'vitest' after `from`, `import` or `import(`. 'vitest/config' and 'my-vitest' do not match.
VITEST_SPECIFIER_RE = re.compile(r"""(\bfrom\s*|\bimport\s*\(?\s*)(['"])vitest\2""")
VITE_PLUS_TEST = "vite-plus/test"


class InputError(Exception):
    pass


class GitError(Exception):
    pass


def substitute(text, tokens):
    for key, value in tokens.items():
        text = text.replace(key, value)
    return text


def substitute_file_text(name, text, tokens):
    """JSON files get JSON-escaped values, so a quote in the pitch cannot break them."""
    if not name.endswith(JSON_SUFFIXES):
        return substitute(text, tokens)
    escaped = {k: json.dumps(v, ensure_ascii=False)[1:-1] for k, v in tokens.items()}
    return substitute(text, escaped)


def is_skill_path(rel):
    """The skill copies are byte-for-byte copies of another repository: no token replacement, no token scan."""
    rel = rel.replace(os.sep, "/")
    return rel == SKILLS_DIR or rel.startswith(SKILLS_DIR + "/")


def copy_symlink(src, dest):
    if os.path.lexists(dest):
        os.remove(dest)
    os.symlink(os.readlink(src), dest)


def copy_tree(source, target, tokens, skip_root_files=()):
    """Copy source into target, substituting tokens in names and text. Existing files are overwritten.
    `skip_root_files` names files at the root of source that are not copied. Files under .claude/skills/ are
    copied byte for byte, and their names are kept.

    Symlinks are copied as symlinks, never followed: os.walk lists a symlink to a directory in
    `dirs` without descending, and shutil.copy would follow a symlink to a file."""
    for root, dirs, files in os.walk(source, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_NAMES)
        rel_root = os.path.relpath(root, source)
        verbatim_root = rel_root != "." and is_skill_path(rel_root)
        dest_root = target if rel_root == "." else os.path.join(target, rel_root if verbatim_root else substitute(rel_root, tokens))
        os.makedirs(dest_root, exist_ok=True)
        for name in dirs:
            src = os.path.join(root, name)
            if os.path.islink(src):
                keep = verbatim_root or is_skill_path(os.path.join(rel_root, name))
                copy_symlink(src, os.path.join(dest_root, name if keep else substitute(name, tokens)))
        for name in sorted(files):
            if name in SKIP_NAMES or (rel_root == "." and name in skip_root_files):
                continue
            src = os.path.join(root, name)
            verbatim = verbatim_root
            dest = os.path.join(dest_root, name if verbatim else substitute(name, tokens))
            if os.path.islink(src):
                copy_symlink(src, dest)
                continue
            if os.path.lexists(dest):
                os.remove(dest)
            if verbatim:
                shutil.copy2(src, dest)
                continue
            try:
                with open(src, encoding="utf-8", newline="") as f:
                    text = f.read()
            except UnicodeDecodeError:
                shutil.copy2(src, dest)
                continue
            with open(dest, "w", encoding="utf-8", newline="") as f:
                f.write(substitute_file_text(name, text, tokens))
            shutil.copymode(src, dest)


def load_overlay(folder):
    """Return the files that overlay.json lists for deletion. A missing folder or manifest is an InputError."""
    if not os.path.isdir(folder):
        raise InputError(f"--vite-plus needs the folder {os.path.relpath(folder, REPO)}/, and this template does not have it")
    manifest = os.path.join(folder, "overlay.json")
    try:
        with open(manifest, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError) as e:
        raise InputError(f"the overlay has no readable overlay.json: {e}")
    deleted = doc.get("delete", []) if isinstance(doc, dict) else None
    if deleted is None or not isinstance(deleted, list) or not all(isinstance(p, str) and p for p in deleted):
        raise InputError('overlay.json must be an object whose "delete" key, when present, is a list of file paths')
    for rel in deleted:
        parts = rel.replace("\\", "/").split("/")
        if rel.startswith(("/", "\\")) or ".." in parts or "" in parts or ".git" in parts[:1]:
            raise InputError(f"overlay.json lists {rel!r}, which is not a relative path inside the product")
        if os.path.lexists(os.path.join(folder, *parts)):
            raise InputError(f"overlay.json deletes {rel!r}, and the overlay also supplies it")
    return deleted


def apply_overlay(folder, target, tokens, deleted):
    """Delete the listed files of the product, then copy the overlay over it with the same token handling."""
    for rel in deleted:
        path = os.path.join(target, *rel.replace("\\", "/").split("/"))
        if not (os.path.islink(path) or os.path.isfile(path)):
            raise InputError(f"overlay.json deletes {rel!r}, and the product has no such file")
        os.remove(path)
    copy_tree(folder, target, tokens, skip_root_files=OVERLAY_META_FILES)


def use_vite_plus_test(target):
    """Rewrite the import source 'vitest' to 'vite-plus/test' in every .ts file outside .claude/. Returns the files changed."""
    changed = []
    for root, dirs, files in os.walk(target, followlinks=False):
        rel_root = os.path.relpath(root, target)
        dirs[:] = sorted(d for d in dirs if d not in (".git", "node_modules") and not (rel_root == "." and d == ".claude"))
        for name in sorted(files):
            path = os.path.join(root, name)
            if not name.endswith(".ts") or os.path.islink(path):
                continue
            try:
                with open(path, encoding="utf-8", newline="") as f:
                    text = f.read()
            except UnicodeDecodeError:
                continue
            rewritten = VITEST_SPECIFIER_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}{VITE_PLUS_TEST}{m.group(2)}", text)
            if rewritten != text:
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.write(rewritten)
                changed.append(os.path.relpath(path, target))
    return changed


def leftover_tokens(target):
    found = []
    for root, dirs, files in os.walk(target, followlinks=False):
        rel_root = os.path.relpath(root, target)
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules") and not is_skill_path(os.path.join(rel_root, d))]
        if is_skill_path(rel_root):
            continue
        for name in dirs + files:
            if TOKEN_RE.search(name):
                found.append(os.path.relpath(os.path.join(root, name), target))
        for name in files:
            path = os.path.join(root, name)
            if os.path.islink(path):
                continue
            try:
                with open(path, encoding="utf-8") as f:
                    if TOKEN_RE.search(f.read()):
                        found.append(os.path.relpath(path, target))
            except UnicodeDecodeError:
                pass
    return sorted(set(found))


def to_kebab(item):
    """SessionPacks becomes session-packs. Anything but StudlyCase raises InputError."""
    if not STUDLY_RE.fullmatch(item):
        raise InputError(f"module name {item!r} must be StudlyCase (Orders, SessionPacks), letters and digits only; a lowercase or kebab-case name is refused")
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "-", item).lower()


def to_pascal(kebab):
    return "".join(word[:1].upper() + word[1:] for word in kebab.split("-"))


def refused_features():
    """Fixed shared names, and every folder that the template has directly under src/ (an import would read the same)."""
    src = os.path.join(TEMPLATE, "src")
    folders = {d for d in os.listdir(src) if os.path.isdir(os.path.join(src, d))} if os.path.isdir(src) else set()
    return SHARED_NAMES | folders


def parse_modules(raw):
    """Return a list of (kebab, pascal) pairs from the --modules value."""
    if raw is None:
        return []
    refused = refused_features()
    seen = {}
    modules = []
    for item in (part.strip() for part in raw.split(",")):
        if not item:
            raise InputError("--modules has an empty name; check for a stray comma or space")
        kebab = to_kebab(item)
        if kebab == SAMPLE_FEATURE:
            raise InputError(f"module name {item!r} is already in the template (src/features/{SAMPLE_FEATURE})")
        if kebab in refused:
            raise InputError(f"module name {item!r} becomes {kebab!r}, which is reserved for shared code")
        if kebab in seen:
            raise InputError(f"module name {item!r} is listed twice: it becomes {kebab!r}, the same as {seen[kebab]!r}")
        seen[kebab] = item
        modules.append((kebab, to_pascal(kebab)))
    return modules


def check_markdown_text(flag, text):
    if not text or " ".join(text.split()) != text or not text.isprintable():
        raise InputError(f"{flag} must be one line of text with single spaces between the words and none around them")
    if any(c in text for c in MARKDOWN_CHARS):
        raise InputError(f"{flag} must not contain any of {' '.join(MARKDOWN_CHARS)}, which Markdown reads as markup")
    if MARKDOWN_START_RE.match(text) or " #" in text:
        raise InputError(f"{flag} must not start like a Markdown list, quote or heading, or have a word that starts with #")


def validate(args):
    check_markdown_text("--name", args.name)
    if any(c in args.name for c in BAD_NAME_CHARS):
        raise InputError(f"--name must not contain any of {' '.join(BAD_NAME_CHARS)}")
    if not SLUG_RE.fullmatch(args.slug) or len(args.slug) > MAX_SLUG:
        raise InputError(f"--slug must be lowercase letters, digits and single hyphens, with a letter or digit at both ends and at most {MAX_SLUG} characters, for example sample-product")
    check_markdown_text("--pitch", args.pitch)
    if not DATE_RE.fullmatch(args.date):
        raise InputError(f"--date must be YYYY-MM-DD, got {args.date!r}")
    try:
        datetime.date.fromisoformat(args.date)
    except ValueError:
        raise InputError(f"--date must be a real date in YYYY-MM-DD form, got {args.date!r}")
    return parse_modules(args.modules)


def run_git(target, *args):
    try:
        run = subprocess.run(["git", *args], cwd=target, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                             text=True, errors="replace")
    except OSError as e:
        raise GitError(f"git {args[0]} did not run: {e}")
    if run.returncode:
        lines = run.stderr.strip().splitlines()
        raise GitError(f"git {args[0]} failed: {lines[-1] if lines else f'exit code {run.returncode}'}")


def is_inside(path, folder):
    """True when path is folder or lies below it. Compares the files, so a symlink or another letter case is seen."""
    while os.path.isdir(folder):
        if os.path.exists(path) and os.path.samefile(path, folder):
            return True
        parent = os.path.dirname(path)
        if parent == path:
            break
        path = parent
    return False


def missing_parents(path):
    """The parent folders of path that do not exist yet, the deepest first."""
    missing = []
    path = os.path.dirname(path)
    while not os.path.lexists(path):
        missing.append(path)
        path = os.path.dirname(path)
    return missing


def roll_back(target, existed, parents):
    """Remove what the run wrote. The target was missing or empty before, so everything in it comes from this run."""
    if not existed:
        shutil.rmtree(target, ignore_errors=True)
        for parent in parents:
            try:
                os.rmdir(parent)
            except OSError:
                pass
        return
    with os.scandir(target) as entries:
        for entry in list(entries):
            if entry.is_dir(follow_symlinks=False):
                shutil.rmtree(entry.path, ignore_errors=True)
            else:
                os.remove(entry.path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--name", required=True, help="product name, e.g. 'Sample Product'")
    ap.add_argument("--slug", required=True, help="product slug, e.g. sample-product; the package is <slug>-frontend")
    ap.add_argument("--pitch", required=True, help="one-line product pitch")
    ap.add_argument("--target", required=True, help="directory to create the repository in")
    ap.add_argument("--modules", help="comma-separated feature names to scaffold, StudlyCase only, e.g. Orders,SessionPacks")
    ap.add_argument("--date", default=datetime.date.today().isoformat(), help="YYYY-MM-DD, default today")
    ap.add_argument("--vite-plus", action="store_true", help="apply overlays/vite-plus/ over the product")
    ap.add_argument("--no-git", action="store_true", help="skip git init and the first commit")
    args = ap.parse_args(argv)

    try:
        modules = validate(args)
        overlay = os.path.join(OVERLAYS, VITE_PLUS)
        deleted = load_overlay(overlay) if args.vite_plus else []
    except InputError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    # Resolved, so a symlinked target is written and rolled back in the folder that it points to.
    target = os.path.realpath(args.target)
    shown = os.path.abspath(args.target)
    for source in (TEMPLATE, MODULE_TEMPLATE, OVERLAYS):
        if is_inside(target, source):
            print(f"error: {shown} is inside {source}, which the script copies from; choose another target", file=sys.stderr)
            return 2
    if os.path.exists(target) and (not os.path.isdir(target) or os.listdir(target)):
        print(f"error: {shown} exists and is not an empty directory; refusing to write into it", file=sys.stderr)
        return 2

    tokens = {"{{PRODUCT_NAME}}": args.name, "{{PRODUCT_SLUG}}": args.slug,
              "{{PRODUCT_PITCH}}": args.pitch, "{{DATE}}": args.date}
    existed = os.path.isdir(target)
    parents = missing_parents(target)
    try:
        os.makedirs(target, exist_ok=True)
        copy_tree(TEMPLATE, target, tokens)
        if args.vite_plus:
            apply_overlay(overlay, target, tokens, deleted)
        for kebab, pascal in modules:
            copy_tree(MODULE_TEMPLATE, target, {**tokens, "{{MODULE}}": kebab, "{{MODULE_PASCAL}}": pascal})
        if args.vite_plus:
            use_vite_plus_test(target)
        left = leftover_tokens(target)
        if left:
            raise InputError("unreplaced {{ tokens remain in: " + ", ".join(left))
        if not args.no_git:
            run_git(target, "init", "-b", "main")
            run_git(target, "add", "-A")
            run_git(target, "commit", "-m", f"Create the {args.name} frontend repo from the Vue template")
    except BaseException as e:
        roll_back(target, existed, parents)
        if isinstance(e, (InputError, GitError)):
            print(f"error: {e}", file=sys.stderr)
            return 1 if isinstance(e, GitError) else 2
        raise

    print(f"Created {shown}")
    print(f"Features: {', '.join([SAMPLE_FEATURE, *(kebab for kebab, _ in modules)])}")
    if args.vite_plus:
        print(f"Overlay: {VITE_PLUS}")
    print("Next: run the setup and check commands in .factory/recipe.yml")
    return 0


if __name__ == "__main__":
    sys.exit(main())
