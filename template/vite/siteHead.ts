import type { Plugin } from 'vite';

import { parseEnv } from '../src/config/envSchema.ts';

type Product = { name: string; pitch: string };

const ESCAPES: Record<string, string> = {
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;',
};

export function escapeHtml(text: string): string {
  return text.replace(/[&<>"']/g, (character) => ESCAPES[character] ?? character);
}

// The title, the description and the robots tag of the document, built from product.json. Only the
// production site lets crawlers in (VUI-051).
export function renderSiteHead(product: Product, isProductionSite: boolean): string {
  return [
    `<title>${escapeHtml(product.name)}</title>`,
    `<meta name="description" content="${escapeHtml(product.pitch)}" />`,
    `<meta name="robots" content="${isProductionSite ? 'index, follow' : 'noindex, nofollow'}" />`,
  ].join('\n    ');
}

export function renderRobotsTxt(isProductionSite: boolean): string {
  return `User-agent: *\n${isProductionSite ? 'Allow: /' : 'Disallow: /'}\n`;
}

// Fills the `<!--site-head-->` marker of index.html. A replacer function, so a `$&` in the pitch is not read
// as a replacement pattern.
export function fillSiteHead(html: string, product: Product, isProductionSite: boolean): string {
  return html.replace('<!--site-head-->', () => renderSiteHead(product, isProductionSite));
}

// Fills the marker in dev and in the build, and writes robots.txt next to the bundle. A build that has no valid
// API URL fails here, with the name of the variable. Only a build can be the production site.
export function siteHead(product: Product): Plugin {
  let isProductionSite = false;
  return {
    name: 'site-head',
    configResolved(config) {
      if (config.command === 'build') isProductionSite = parseEnv(config.env).isProductionSite;
    },
    transformIndexHtml: (html) => fillSiteHead(html, product, isProductionSite),
    generateBundle() {
      this.emitFile({
        type: 'asset',
        fileName: 'robots.txt',
        source: renderRobotsTxt(isProductionSite),
      });
    },
  };
}
