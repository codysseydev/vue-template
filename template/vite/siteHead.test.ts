// @vitest-environment node
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

import { build } from 'vite';
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest';

import { escapeHtml, fillSiteHead, renderRobotsTxt, renderSiteHead, siteHead } from './siteHead';

const product = { name: `Tom's <Pack> & "Co"`, pitch: `It's a $& <b>bold</b> pitch & more` };
const plainProduct = { name: 'Orders', pitch: 'One line.' };

describe('renderSiteHead', () => {
  it('escapes the name and the pitch', () => {
    const head = renderSiteHead(product, true);

    expect(head).toContain('<title>Tom&#39;s &lt;Pack&gt; &amp; &quot;Co&quot;</title>');
    expect(head).toContain(
      '<meta name="description" content="It&#39;s a $&amp; &lt;b&gt;bold&lt;/b&gt; pitch &amp; more" />',
    );
  });

  it('keeps crawlers out unless the site is the production site', () => {
    expect(renderSiteHead(product, false)).toContain('content="noindex, nofollow"');
    expect(renderSiteHead(product, true)).toContain('content="index, follow"');
  });
});

describe('renderRobotsTxt', () => {
  it('disallows everything unless the site is the production site', () => {
    expect(renderRobotsTxt(false)).toBe('User-agent: *\nDisallow: /\n');
    expect(renderRobotsTxt(true)).toBe('User-agent: *\nAllow: /\n');
  });
});

describe('escapeHtml', () => {
  it('escapes the five characters of HTML', () => {
    expect(escapeHtml(`&<>"'`)).toBe('&amp;&lt;&gt;&quot;&#39;');
  });
});

describe('fillSiteHead', () => {
  it('fills the marker of index.html with the head of the site', () => {
    const html = fillSiteHead('<head><!--site-head--></head>', product, false);

    expect(html).toContain('<title>Tom&#39;s');
    expect(html).toContain('It&#39;s a $&amp;');
    expect(html).not.toContain('<!--site-head-->');
  });
});
let root = '';

beforeAll(() => {
  root = mkdtempSync(join(tmpdir(), 'site-head-'));
  writeFileSync(join(root, 'index.html'), '<html><head><!--site-head--></head></html>');
});

afterAll(() => {
  rmSync(root, { recursive: true, force: true });
});

// A real build of one page with only this plugin, kept in memory. Returns each output file by name.
async function buildSite(environment: string, apiBaseUrl = 'https://api.example.test') {
  vi.stubEnv('VITE_APP_ENVIRONMENT', environment);
  vi.stubEnv('VITE_API_BASE_URL', apiBaseUrl);
  try {
    const result = await build({
      configFile: false,
      root,
      logLevel: 'silent',
      plugins: [siteHead(plainProduct)],
      build: { write: false },
    });
    const outputs = [result].flat().flatMap((bundle) => ('output' in bundle ? bundle.output : []));
    return new Map(
      outputs.map((file) => [
        file.fileName,
        String(file.type === 'asset' ? file.source : file.code),
      ]),
    );
  } finally {
    vi.unstubAllEnvs();
  }
}

describe('siteHead in a build', () => {
  it.each([
    ['production', 'index, follow', 'User-agent: *\nAllow: /\n'],
    ['staging', 'noindex, nofollow', 'User-agent: *\nDisallow: /\n'],
  ])('writes the head and robots.txt for %s', async (environment, robots, robotsTxt) => {
    const files = await buildSite(environment);

    expect(files.get('index.html')).toContain(`<meta name="robots" content="${robots}" />`);
    expect(files.get('index.html')).toContain('<title>Orders</title>');
    expect(files.get('robots.txt')).toBe(robotsTxt);
  });

  it('fails with the name of the variable when the API URL is missing', async () => {
    await expect(buildSite('production', '')).rejects.toThrow(/VITE_API_BASE_URL/);
  });
});
