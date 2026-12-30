import { globSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { expect, it } from 'vitest';

type GuardRow = {
  id: string;
  files: string[];
  /** Globs where the rule itself allows the match. */
  except?: string[];
  pattern: RegExp;
  /** Returns the allowlist key of a violation, or null when the match is fine. Default: the file path. */
  judge?: (match: RegExpExecArray, file: string) => string | null;
  allowlist: { key: string; reason: string }[];
  fix: string;
};

const ROOT = join(import.meta.dirname, '..');

// Strings, templates and comments. The lookbehinds keep `://` and an escaped `/` in a regex literal
// from opening a comment.
const TOKEN =
  /(['"])(?:\\.|(?!\1)[^\\\n])*\1|`(?:\\[\s\S]|[^\\`])*`|(?<!\\)\/\*[\s\S]*?\*\/|(?<![:\\])\/\/.*/g;

/** Blanks the comments of a code file and lists its quoted strings. Any other file is plain text. */
function readSource(file: string): { text: string; quoted: [number, number][] } {
  const raw = readFileSync(join(ROOT, file), 'utf8');
  const quoted: [number, number][] = [];
  if (!/\.[cm]?[jt]sx?$/.test(file)) return { text: raw, quoted };
  const text = raw.replace(TOKEN, (token, quote: string | undefined, start: number) => {
    if (quote !== undefined) quoted.push([start, start + token.length]);
    return token.startsWith('/') ? token.replace(/[^\n]/g, ' ') : token;
  });
  return { text, quoted };
}

/** The regular files that match. A glob such as `Dockerfile*` also matches a folder, and a folder cannot be read. */
const listFiles = (patterns: string[], exclude: string[] = []): string[] =>
  globSync(patterns, { cwd: ROOT, exclude })
    .filter((path) => statSync(join(ROOT, path), { throwIfNoEntry: false })?.isFile() === true)
    .sort();

const rowIds: string[] = [];

function guardRow({ id, files, except = [], pattern, judge, allowlist, fix }: GuardRow): void {
  rowIds.push(id);
  it(`${id} finds no violation`, () => {
    const problems: string[] = [];
    const suppressed = new Set<string>();
    const everyMatch = new RegExp(pattern, `${pattern.flags.replace('g', '')}g`);
    if (rowIds.filter((other) => other === id).length > 1) {
      problems.push(`${id} is the id of more than one row. Give each row its own id.`);
    }
    if (listFiles(files).length === 0) {
      problems.push(`${id} scans no file: ${files.join(', ')} matches nothing in ${ROOT}`);
    }
    for (const path of listFiles(files, except)) {
      const file = path.replaceAll('\\', '/');
      const { text, quoted } = readSource(file);
      for (const match of text.matchAll(everyMatch)) {
        if (quoted.some(([start, end]) => match.index > start && match.index < end)) continue;
        const key = judge ? judge(match, file) : file;
        if (key === null) continue;
        if (allowlist.some((entry) => entry.key === key)) {
          suppressed.add(key);
          continue;
        }
        const line = text.slice(0, match.index).split('\n').length;
        const violation = `${id} ${file}:${line} ${match[0].replace(/\s+/g, ' ')}`.trim();
        const entry = key === file ? '' : ` (key: ${key})`;
        problems.push(`${violation}${entry}\n  Fix: ${fix}`);
      }
    }
    for (const { key, reason } of allowlist) {
      if (reason.trim() === '') problems.push(`${id} allowlist entry "${key}" has no reason.`);
      if (!suppressed.has(key)) {
        problems.push(
          `${id} allowlist entry "${key}" (${reason}) matches no violation: delete the entry.`,
        );
      }
    }
    expect(problems.join('\n')).toBe('');
  });
}

const VUE_FILES = ['*.vue', '!(node_modules)/**/*.vue'];
const INSTALLED = ['**/node_modules/**'];

const TAG_BODY = /(?:"[^"]*"|'[^']*'|[^'">])*/.source;
const START_TAG = new RegExp(
  [
    String.raw`<!--[\s\S]*?-->`,
    String.raw`<(script|style)(?=[\s/>])${TAG_BODY}(?<!/)>[\s\S]*?</\1\s*>`,
    String.raw`\{\{[\s\S]*?\}\}`,
    String.raw`<[a-zA-Z][^\s/>"']*(?<attributes>${TAG_BODY})>`,
  ].join('|'),
);

/** The attributes of a start tag by name. One without a value maps to an empty string. */
function attributesOf(tag: RegExpExecArray): Map<string, string> {
  const attribute = /([^\s"'<>/=]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'<>=`]+)))?/g;
  const attributes = new Map<string, string>();
  for (const match of (tag.groups?.attributes ?? '').matchAll(attribute)) {
    attributes.set(match[1] ?? '', match[2] ?? match[3] ?? match[4] ?? '');
  }
  return attributes;
}

const SANITIZERS: string[] = [];

/** Whether the expression is one call of a listed sanitizer and nothing else. */
function isSanitized(expression: string): boolean {
  const call = /^\s*([\w$.]+)\s*\(/.exec(expression);
  if (call === null || !SANITIZERS.includes(call[1] ?? '')) return false;
  // Quoted text goes first, so a parenthesis inside a string does not count.
  const rest = expression
    .slice(call[0].length)
    .replace(/(['"`])(?:\\.|(?!\1)[^\\])*\1/g, '')
    .trim();
  let depth = 1;
  for (let i = 0; i < rest.length; i += 1) {
    if (rest.charAt(i) === '(') depth += 1;
    if (rest.charAt(i) === ')') depth -= 1;
    if (depth === 0) return i === rest.length - 1;
  }
  return false;
}

guardRow({
  id: 'VSEC-xxx-v-html',
  files: VUE_FILES,
  except: INSTALLED,
  pattern: START_TAG,
  judge: (match, file) => {
    const value = attributesOf(match).get('v-html');
    return value === undefined || isSanitized(value) ? null : file;
  },
  allowlist: [],
  fix: 'Pass the value through a sanitizer named in SANITIZERS, as in v-html="sanitizeHtml(post.body)", or render it as text with {{ }}.',
});

guardRow({
  id: 'VSFC-029',
  files: VUE_FILES,
  except: INSTALLED,
  pattern: START_TAG,
  judge: (match, file) => {
    const attributes = attributesOf(match);
    const isSlot = [...attributes.keys()].some((name) => /^(?:#|v-slot(?::|$))/.test(name));
    if (isSlot && /^<template(?=[\s/>])/.test(match[0])) return null;
    const keyed = attributes.has(':key') || attributes.has('v-bind:key');
    return attributes.has('v-for') && !keyed ? file : null;
  },
  allowlist: [],
  fix: 'Add a :key with a stable id of the item, such as :key="user.id". On <template v-for> the key goes on the <template> tag.',
});

guardRow({
  id: 'VSFC-030',
  files: VUE_FILES,
  except: INSTALLED,
  pattern: START_TAG,
  judge: (match, file) => {
    const attributes = attributesOf(match);
    const conditional = attributes.has('v-if') || attributes.has('v-else-if');
    return attributes.has('v-for') && conditional ? file : null;
  },
  allowlist: [],
  fix: 'Loop over a computed list that is already filtered, or move the v-if to an element inside <template v-for>.',
});

guardRow({
  id: 'VSFC-005',
  files: VUE_FILES,
  except: INSTALLED,
  pattern: /^/,
  judge: (_match, file) => {
    const name = /^src\/(?:.*\/)?components\/(?:.*\/)?([^/]+)\.vue$/.exec(file)?.[1];
    if (name === undefined) return null;
    const words = name.split(/[-_]|(?<=[a-z\d])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])/).filter(Boolean);
    return words.length > 1 ? null : file;
  },
  allowlist: [],
  fix: 'Rename the file to two or more words, such as UserCard.vue instead of Card.vue.',
});

const EXACT_VERSION = /^\d+\.\d+\.\d+$/;

guardRow({
  id: 'VTOOL-003',
  files: ['package.json', '!(node_modules)/**/package.json'],
  except: INSTALLED,
  pattern: /^/,
  judge: (match, file) => {
    let manifest: {
      dependencies?: Record<string, string>;
      devDependencies?: Record<string, string>;
    };
    try {
      manifest = JSON.parse(match.input);
    } catch {
      return `${file} is not valid JSON`;
    }
    const versions = new Map(
      Object.entries({ ...manifest.dependencies, ...manifest.devDependencies }),
    );
    const checker = versions.get('vue-tsc');
    if (checker === undefined) return null;
    const typescript = versions.get('typescript') ?? '';
    const pinned = EXACT_VERSION.test(checker) && EXACT_VERSION.test(typescript);
    return pinned && typescript.startsWith('6.') ? null : file;
  },
  allowlist: [],
  fix: 'In the package that runs vue-tsc, pin "typescript" to one exact 6.x version, such as "6.0.3", and "vue-tsc" to one exact 3.4.x version, such as "3.4.5".',
});

guardRow({
  id: 'VTOOL-011',
  files: ['package.json'],
  pattern:
    /^(?![\s\S]*"packageManager"\s*:\s*"pnpm@\d+\.\d+\.\d+(?:-[\w.-]+)?(?:\+sha\d+\.[\da-f]+)?")|"packageManager"\s*:\s*[{[]/,
  allowlist: [],
  fix: 'Set "packageManager" to one exact version, for example "pnpm@12.31.0", and remove devEngines.packageManager.',
});

const IMAGE_TAG = /^<(?:img|NuxtImg|nuxt-img)(?=[\s/>])/;
const STATIC_TAG = /^<(?:div|span)(?=[\s/>])/;
const HAS_ALT = /^(?:alt|(?::|v-bind:)alt(?:\.[\w-]+)*|v-bind|:)$/;
const CLICK_LISTENER = /^(?:@|v-on:)click(?:\.[^\s=]+)*$/;

guardRow({
  id: 'VUI-023',
  files: VUE_FILES,
  except: INSTALLED,
  pattern: START_TAG,
  judge: (match, file) => {
    if (!IMAGE_TAG.test(match[0])) return null;
    const names = [...attributesOf(match).keys()];
    return names.some((name) => HAS_ALT.test(name)) ? null : file;
  },
  allowlist: [],
  fix: 'Add an alt that says what the image shows, or alt="" when it only decorates the page.',
});

guardRow({
  id: 'VUI-020',
  files: VUE_FILES,
  except: INSTALLED,
  pattern: START_TAG,
  judge: (match, file) => {
    if (!STATIC_TAG.test(match[0])) return null;
    return [...attributesOf(match)].some(
      ([name, value]) => CLICK_LISTENER.test(name) && value.trim() !== '',
    )
      ? file
      : null;
  },
  allowlist: [],
  fix: 'Use a <button type="button"> for an action and an <a> or <RouterLink> for a navigation, instead of a click listener on a <div> or <span>.',
});
