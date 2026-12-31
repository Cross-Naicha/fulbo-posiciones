// Run from anywhere: node tests/verify-structure.mjs
// No dependencies, network requests or mutations.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';

const root = fileURLToPath(new URL('../', import.meta.url));
const site = new URL('https://example.test/fulbo-posiciones/');
const modules = ['competicion', 'analytics', 'entretenimiento', 'editorial', 'administracion', 'shared'];
const absolute = file => path.join(root, file);
const read = file => fs.readFileSync(absolute(file), 'utf8');
const walk = dir => fs.readdirSync(absolute(dir), { withFileTypes: true }).flatMap(entry => {
  const item = path.posix.join(dir, entry.name);
  return entry.isDirectory() ? walk(item) : [item];
});
const files = modules.flatMap(walk);
const pages = ['index.html', ...files.filter(file => file.endsWith('.html'))];
const scripts = ['sw.js', ...files.filter(file => file.endsWith('.js'))];
const styles = files.filter(file => file.endsWith('.css'));
const stripComments = html => html.replace(/<!--[\s\S]*?-->/g, '');

// These resources were already missing before this migration. No data is invented.
const knownMissing = new Set([
  'data/players/index.json',
  'data/clasificacion_mundial.json',
  'shared/styles/data/img/Chiqui.jpg',
  'shared/styles/data/img/Naicha.jpg'
]);
const legacyWarnings = new Set();
let checked = 0;

function checkPath(value, base, context) {
  if (!value || value.includes('${') || value.startsWith('#')) return;
  const url = new URL(value, base);
  if (url.origin !== site.origin) return; // External services are deliberately not contacted.
  assert.ok(url.pathname.startsWith(site.pathname), `${context}: outside project: ${value}`);
  const relative = decodeURIComponent(url.pathname.slice(site.pathname.length)) || 'index.html';
  if (!fs.existsSync(absolute(relative))) {
    if (knownMissing.has(relative)) {
      legacyWarnings.add(relative);
      return;
    }
    assert.fail(`${context}: missing ${relative}`);
  }
  checked++;
}

for (const page of pages) {
  const html = stripComments(read(page));
  const url = new URL(page, site);
  const baseTag = html.match(/<base\s+href=["']([^"']+)["']/i);
  const base = new URL(baseTag?.[1] || './', url);
  assert.equal(base.href, site.href, `${page}: base must resolve to the Pages project root`);
  for (const match of html.replace(/<base\b[^>]*>/ig, '').matchAll(/\b(?:href|src)\s*=\s*["']([^"']+)["']/g)) {
    checkPath(match[1], base, page);
  }
  for (const match of html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)) {
    if (!/\bsrc\s*=|\btype\s*=/i.test(match[1]) && match[2].trim()) {
      assert.doesNotThrow(() => new vm.Script(match[2]), `${page}: invalid inline JS syntax`);
    }
  }
  // Check literal data references within inline script blocks as well.
  for (const match of html.matchAll(/\bdata\/[\w/-]+\.json\b/g)) {
    checkPath(match[0], base, page);
  }
}

// Each original page has a compatibility redirect, including search and hash.
for (const page of pages.filter(file => file !== 'index.html')) {
  const legacy = path.posix.basename(page);
  const stub = read(legacy);
  const script = stub.match(/<script>([\s\S]*?)<\/script>/)?.[1];
  assert.ok(script, `${legacy}: redirect missing`);
  let target;
  vm.runInNewContext(script, {
    location: { search: '?id=12&foo=bar', hash: '#detalle', replace: value => { target = value; } }
  });
  assert.equal(target, `${page}?id=12&foo=bar#detalle`, `${legacy}: wrong redirect`);
  checkPath(page, site, legacy);
}

for (const file of scripts) {
  const result = spawnSync(process.execPath, ['--check', absolute(file)], { encoding: 'utf8' });
  assert.equal(result.status, 0, `${file}: invalid JS syntax\n${result.stderr}`);
  for (const match of read(file).matchAll(/\bdata\/[\w/-]+\.json\b/g)) {
    checkPath(match[0], site, file);
  }
}

for (const file of styles) {
  for (const match of read(file).matchAll(/url\(\s*['"]?([^'"\)]+)['"]?\s*\)/g)) {
    checkPath(match[1], new URL(file, site), file);
  }
}

// The precache list used by the root service worker must contain valid paths.
const cacheList = read('sw.js').match(/const urlsToCache\s*=\s*\[([\s\S]*?)\];/);
assert.ok(cacheList, 'Service worker cache list missing');
for (const match of cacheList[1].matchAll(/["']([^"']+)["']/g)) {
  checkPath(match[1], site, 'sw.js precache');
}
const manifest = JSON.parse(read('manifest.json'));
checkPath(manifest.start_url, site, 'manifest.json');
for (const icon of manifest.icons) checkPath(icon.src, site, 'manifest.json');

console.log(`OK: ${pages.length} pages, ${pages.length - 1} redirects, ${scripts.length} scripts, ${styles.length} styles, ${checked} local references.`);
if (legacyWarnings.size) console.log('Preexisting unresolved references (not changed):\n' + [...legacyWarnings].map(file => '  - ' + file).join('\n'));
