import { readFileSync } from 'node:fs';
import { join } from 'node:path';

import { describe, expect, it } from 'vitest';

const styles = readFileSync(join(import.meta.dirname, 'styles.css'), 'utf8');

function readColorTokens(css: string): Map<string, string> {
  const tokens = new Map<string, string>();
  for (const match of css.matchAll(/--color-([a-z-]+):\s*(#[0-9a-f]{6});/g)) {
    tokens.set(match[1] ?? '', match[2] ?? '');
  }
  return tokens;
}

function luminance(hex: string): number {
  const [red = 0, green = 0, blue = 0] = [1, 3, 5].map((start) => {
    const channel = parseInt(hex.slice(start, start + 2), 16) / 255;
    return channel <= 0.03928 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * red + 0.7152 * green + 0.0722 * blue;
}

function contrast(foreground: string, background: string): number {
  const [lighter = 0, darker = 0] = [luminance(foreground), luminance(background)].toSorted(
    (a, b) => b - a,
  );
  return (lighter + 0.05) / (darker + 0.05);
}

// Each text token on every surface it is used on. A UI border needs 3:1, text needs 4.5:1 (VUI-032).
const TEXT_PAIRS: [text: string, surface: string][] = [
  ['strong', 'surface'],
  ['body', 'surface'],
  ['muted', 'surface'],
  ['accent', 'surface'],
  ['danger', 'danger-surface'],
  ['on-accent', 'accent'],
  ['on-accent', 'accent-hover'],
  ['strong', 'surface-raised'],
];
const BORDER_PAIRS: [border: string, surface: string][] = [
  ['subtle', 'surface'],
  ['accent', 'surface'],
  ['focus', 'surface'],
];

describe('design tokens', () => {
  const tokens = readColorTokens(styles);

  function color(name: string): string {
    const value = tokens.get(name);
    if (value === undefined) throw new Error(`The @theme block has no --color-${name}.`);
    return value;
  }

  it.each(TEXT_PAIRS)('%s text on %s reaches 4.5:1', (text, surface) => {
    expect(contrast(color(text), color(surface))).toBeGreaterThanOrEqual(4.5);
  });

  it.each(BORDER_PAIRS)('the %s border on %s reaches 3:1', (border, surface) => {
    expect(contrast(color(border), color(surface))).toBeGreaterThanOrEqual(3);
  });
});
