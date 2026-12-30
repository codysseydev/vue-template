"""The Vite+ overlay must not drift from the template it is applied to.

Everything that is meant to differ is listed below. Any other difference fails the test, so a change to template/ that
the overlay does not follow is caught here. Standard library only: the lint and format blocks of the overlay's
vite.config.ts are JavaScript object literals, and `js_literal` reads them."""
import json, os, re, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TEMPLATE = os.path.join(REPO, "template")
OVERLAY = os.path.join(REPO, "overlays", "vite-plus")

# package.json: the scripts and the dev dependencies that differ, and nothing else.
SCRIPTS_CHANGED = {"dev", "build", "preview", "lint", "format", "check", "test"}
SCRIPTS_ADDED = {"prepare"}
DEPENDENCIES_REMOVED = {"oxfmt", "oxlint", "oxlint-tsgolint", "vitest"}  # Vite+ brings its own copies
DEPENDENCIES_CHANGED = {"vite"}  # an alias, through the catalog
DEPENDENCIES_ADDED = {"vite-plus"}
# pnpm-workspace.yaml: the top-level keys that only the overlay has.
WORKSPACE_ADDED = {"catalog", "overrides"}
# The options of the lint block that .oxlintrc.json does not have.
LINT_OPTIONS_ADDED = {"typeCheck": False}
# The ids that only the overlay's comments name: typeCheck is false because of VTOOL-014.
LINT_COMMENT_IDS_ADDED = ["VTOOL-014"]


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return f.read()


def read_json(*parts):
    return json.loads(read(*parts))


def scan(text):
    """Split JavaScript or JSONC text into (kind, value) tokens. Comments come out as ('comment', text)."""
    tokens, i = [], 0
    while i < len(text):
        c = text[i]
        if c.isspace():
            i += 1
        elif text.startswith("//", i):
            end = text.find("\n", i)
            end = len(text) if end < 0 else end
            tokens.append(("comment", text[i:end]))
            i = end
        elif text.startswith("/*", i):
            end = text.index("*/", i) + 2
            tokens.append(("comment", text[i:end]))
            i = end
        elif c in "'\"":
            j = i + 1
            while text[j] != c:
                j += 2 if text[j] == "\\" else 1
            tokens.append(("string", re.sub(r"\\(.)", r"\1", text[i + 1:j]) if c == "'" else json.loads(text[i:j + 1])))
            i = j + 1
        elif re.match(r"[A-Za-z_$]", c):
            m = re.compile(r"[\w$]+").match(text, i)
            tokens.append(("name", m.group()))
            i = m.end()
        elif re.match(r"-?\d", text[i:i + 2]):
            m = re.compile(r"-?\d+(?:\.\d+)?").match(text, i)
            tokens.append(("number", float(m.group()) if "." in m.group() else int(m.group())))
            i = m.end()
        else:
            tokens.append(("punct", c))
            i += 1
    return tokens


def js_literal(tokens, pos=0):
    """Parse one object, array or scalar literal from tokens[pos]. Returns (value, next position). Comments are skipped."""
    tokens = [t for t in tokens if t[0] != "comment"] if pos == 0 else tokens
    kind, value = tokens[pos]
    if (kind, value) == ("punct", "{"):
        result, pos = {}, pos + 1
        while tokens[pos] != ("punct", "}"):
            key = tokens[pos][1]
            assert tokens[pos + 1] == ("punct", ":"), tokens[pos:pos + 3]
            result[key], pos = js_literal(tokens, pos + 2)
            if tokens[pos] == ("punct", ","):
                pos += 1
        return result, pos + 1
    if (kind, value) == ("punct", "["):
        result, pos = [], pos + 1
        while tokens[pos] != ("punct", "]"):
            item, pos = js_literal(tokens, pos)
            result.append(item)
            if tokens[pos] == ("punct", ","):
                pos += 1
        return result, pos + 1
    if kind == "name":
        return {"true": True, "false": False, "null": None}[value], pos + 1
    return value, pos + 1


def block(text, key):
    """The source text of `key: { ... }` at the first match, braces balanced, comments and strings respected."""
    start = re.search(r"\b" + re.escape(key) + r":\s*\{", text)
    assert start, f"no `{key}: {{` in the text"
    depth, i = 0, start.end() - 1
    while True:
        c = text[i]
        if text.startswith("//", i):
            i = text.find("\n", i)
            continue
        if c in "'\"":
            i += 1
            while text[i] != c:
                i += 2 if text[i] == "\\" else 1
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[start.end() - 1:i + 1]
        i += 1


def parse_block(text, key):
    return js_literal(scan(block(text, key)))[0]


def rule_id_comments(text):
    """The ids that the comments name, in order: `// VSFC-011` gives VSFC-011, `// VTOOL-007, VTOOL-008: ...` gives both."""
    ids = []
    for kind, value in scan(text):
        if kind == "comment" and (m := re.match(r"//\s*((?:[A-Z]+-\d+(?:, )?)+)", value)):
            ids += re.findall(r"[A-Z]+-\d+", m.group(1))
    return ids


def workspace_blocks(text):
    """{top-level key: its lines without comments and blank lines}"""
    blocks, key = {}, None
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if m := re.match(r"([A-Za-z]\w*):", line):
            key = m.group(1)
            blocks[key] = [line.replace('"', "'")]
        else:
            blocks[key].append(line.replace('"', "'"))
    return blocks


class OverlayDriftTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = read_json(OVERLAY, "overlay.json")
        cls.config = read(OVERLAY, "vite.config.ts")

    def test_every_deleted_file_exists_in_the_template(self):
        for rel in self.manifest["delete"]:
            self.assertTrue(os.path.isfile(os.path.join(TEMPLATE, *rel.split("/"))), f"{rel} is not in template/")

    def test_the_overlay_replaces_a_file_that_the_template_has_or_adds_a_new_one_but_never_both_deletes_and_supplies_it(self):
        for rel in self.manifest["delete"]:
            self.assertFalse(os.path.exists(os.path.join(OVERLAY, *rel.split("/"))), rel)

    def test_package_json_differs_in_the_listed_keys_only(self):
        plain, vp = read_json(TEMPLATE, "package.json"), read_json(OVERLAY, "package.json")
        self.assertEqual({k: v for k, v in plain.items() if k not in ("scripts", "devDependencies")},
                         {k: v for k, v in vp.items() if k not in ("scripts", "devDependencies")})
        self.assertEqual(list(plain), list(vp), "the keys keep their order")
        scripts = {name for name in plain["scripts"] if plain["scripts"][name] != vp["scripts"].get(name)}
        self.assertEqual(SCRIPTS_CHANGED, scripts)
        self.assertEqual(SCRIPTS_ADDED, set(vp["scripts"]) - set(plain["scripts"]))
        self.assertEqual(set(), set(plain["scripts"]) - set(vp["scripts"]), "the overlay keeps every script name")
        before, after = plain["devDependencies"], vp["devDependencies"]
        self.assertEqual(DEPENDENCIES_REMOVED, set(before) - set(after))
        self.assertEqual(DEPENDENCIES_ADDED, set(after) - set(before))
        self.assertEqual(DEPENDENCIES_CHANGED, {n for n in set(before) & set(after) if before[n] != after[n]})
        self.assertEqual("catalog:", after["vite"])
        self.assertEqual("catalog:", after["vite-plus"])

    def test_no_script_of_the_overlay_calls_a_tool_that_vite_plus_replaces(self):
        for name, command in read_json(OVERLAY, "package.json")["scripts"].items():
            if name != "typecheck":
                self.assertIsNone(re.search(r"(?<![\w-])(vite|vitest|oxlint|oxfmt)(?![\w-])", command), f"{name}: {command}")

    def test_the_lint_block_has_the_rules_and_the_overrides_of_the_oxlintrc(self):
        plain = js_literal(scan(read(TEMPLATE, ".oxlintrc.json")))[0]
        lint = parse_block(self.config, "lint")
        for key in ("plugins", "categories", "ignorePatterns", "rules", "overrides"):
            self.assertEqual(plain[key], lint[key], key)
        self.assertEqual({**plain["options"], **LINT_OPTIONS_ADDED}, lint["options"])
        self.assertEqual(set(plain) - {"$schema"}, set(lint), "the lint block has no other keys")

    def test_the_lint_block_keeps_the_rule_id_comments_in_order(self):
        ids = rule_id_comments(block(self.config, "lint"))
        for extra in LINT_COMMENT_IDS_ADDED:
            ids.remove(extra)
        self.assertEqual(rule_id_comments(read(TEMPLATE, ".oxlintrc.json")), ids)

    def test_the_fmt_block_has_the_settings_of_the_oxfmtrc(self):
        plain = js_literal(scan(read(TEMPLATE, ".oxfmtrc.json")))[0]
        plain.pop("$schema")
        self.assertEqual(plain, parse_block(self.config, "fmt"))

    def test_the_config_keeps_the_server_the_test_block_and_the_imports_of_the_template(self):
        plain = read(TEMPLATE, "vite.config.ts")
        for key in ("server", "test"):
            self.assertEqual(block(plain, key) if key == "test" else re.search(r"server: \{[^}]*\}", plain).group(),
                             block(self.config, key) if key == "test" else re.search(r"server: \{[^}]*\}", self.config).group(), key)
        for line in ("import tailwindcss from '@tailwindcss/vite';", "import vue from '@vitejs/plugin-vue';",
                     "import product from './src/config/product.json' with { type: 'json' };",
                     "import { siteHead } from './vite/siteHead.ts';"):
            self.assertIn(line, plain)
            self.assertIn(line, self.config)
        self.assertIn("plugins: lazyPlugins(() => [vue(), tailwindcss(), siteHead(product)]),", self.config)
        self.assertIn("plugins: [vue(), tailwindcss(), siteHead(product)],", plain)

    def test_the_config_follows_the_vite_plus_rules(self):
        lint = parse_block(self.config, "lint")
        self.assertIs(True, lint["options"]["typeAware"])
        self.assertIs(False, lint["options"]["typeCheck"])
        self.assertNotIn("declare module '*.vue'", "".join(read(OVERLAY, f) for f in os.listdir(OVERLAY) if f.endswith(".ts")))
        self.assertFalse(os.path.exists(os.path.join(OVERLAY, ".oxlintrc.json")))
        self.assertFalse(os.path.exists(os.path.join(OVERLAY, ".oxfmtrc.json")))
        self.assertEqual("vp staged\n", read(OVERLAY, ".vite-hooks", "pre-commit"))
        self.assertTrue(os.access(os.path.join(OVERLAY, ".vite-hooks", "pre-commit"), os.X_OK))

    def test_the_workspace_differs_by_the_catalog_and_the_overrides_only(self):
        plain, vp = workspace_blocks(read(TEMPLATE, "pnpm-workspace.yaml")), workspace_blocks(read(OVERLAY, "pnpm-workspace.yaml"))
        self.assertEqual(WORKSPACE_ADDED, set(vp) - set(plain))
        self.assertEqual(set(), set(plain) - set(vp))
        for key in plain:
            self.assertEqual(plain[key], vp[key], key)
        self.assertEqual(["catalog:", "  vite: npm:@voidzero-dev/vite-plus-core@8.4.5000", "  vite-plus: 1.12.0"], vp["catalog"])
        self.assertEqual(["overrides:", "  vite@*: 'catalog:'"], vp["overrides"])

    def test_the_lockfile_pins_the_tools_that_the_catalog_names(self):
        lock = read(OVERLAY, "pnpm-lock.yaml")
        self.assertIn("vite-plus:\n        specifier: 'catalog:'\n        version: 1.12.0", lock)
        self.assertIn("specifier: npm:@voidzero-dev/vite-plus-core@8.4.5000", lock)

    def test_the_playwright_config_differs_in_the_two_commands_only(self):
        plain = read(TEMPLATE, "playwright.config.ts")
        self.assertEqual(plain.replace("pnpm exec vite build", "pnpm exec vp build").replace("pnpm exec vite preview", "pnpm exec vp preview"),
                         read(OVERLAY, "playwright.config.ts"))

    def test_dependabot_ignores_what_the_overlay_ignores_and_the_catalog_tools(self):
        def ignored(text):
            return set(re.findall(r"- dependency-name: (\S+)", text))
        plain, vp = ignored(read(TEMPLATE, ".github", "dependabot.yml")), ignored(read(OVERLAY, ".github", "dependabot.yml"))
        self.assertEqual({"vite", "vite-plus"}, vp - plain)
        self.assertEqual(set(), plain - vp)

    def test_every_file_of_the_overlay_is_named_here_or_replaces_a_file_of_the_template(self):
        listed = {"overlay.json", "README.md", "pnpm-lock.yaml", ".vite-hooks/pre-commit"}
        for base, dirs, names in os.walk(OVERLAY):
            for name in names:
                rel = os.path.relpath(os.path.join(base, name), OVERLAY).replace(os.sep, "/")
                self.assertTrue(rel in listed or os.path.exists(os.path.join(TEMPLATE, rel)), f"{rel} is in neither the template nor the list")


class ParserTest(unittest.TestCase):
    def test_the_literal_parser_reads_comments_quotes_trailing_commas_and_nesting(self):
        text = "x: { a: 'it\\'s', 'b-c': [1, -2.5, true, null,], /* c */ d: { e: \"f\" }, // g\n}"
        self.assertEqual({"a": "it's", "b-c": [1, -2.5, True, None], "d": {"e": "f"}}, parse_block(text, "x"))

    def test_a_brace_in_a_string_or_a_comment_does_not_end_a_block(self):
        self.assertEqual({"a": "}", "b": 1}, parse_block("k: { a: '}', // }\n b: 1 }\nrest: {}", "k"))


if __name__ == "__main__":
    unittest.main()
