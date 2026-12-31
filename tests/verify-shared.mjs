// Tests shared components and data access without contacting payment, JSONBin or other remote services.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const read = file => fs.readFileSync(path.join(root, file), 'utf8');
const site = new URL('https://example.test/fulbo-posiciones/');
const configCode = read('shared/config/site.js');
const dataCode = read('shared/services/data.js');
const shellCode = read('shared/components/shell.js');
const buttonCode = read('shared/scripts/boton.js');

// Minimal DOM harness for the shared components. It exercises their real code,
// including event wiring, independently of any particular browser installation.
class Element {
  constructor(tag, text = '') {
    this.tag = tag; this.textContent = text; this.children = []; this.dataset = {};
    this.attrs = {}; this.className = '';
    this.classList = {
      contains: x => this.className.split(/\s+/).includes(x),
      toggle: (x, on) => {
        const set = new Set(this.className.split(/\s+/).filter(Boolean));
        on ? set.add(x) : set.delete(x);
        this.className = [...set].join(' ');
      }
    };
  }
  setAttribute(key, value) { this.attrs[key] = String(value); }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  contains(node) { return node === this || this.children.some(child => child.contains(node)); }
  focus() { this.focused = true; }
}
const all = node => [node, ...node.children.flatMap(all)];

function createPage(url, pageText) {
  const containers = [];
  const listeners = {};
  for (const [name, key] of [['nav', 'fulboNav'], ['fab', 'fulboFab'], ['footer', 'fulboFooter']]) {
    const match = pageText.match(new RegExp(`data-fulbo-${name}="([^"]+)"`));
    if (match) {
      const node = new Element(name);
      node.dataset[key] = match[1];
      if (name === 'fab') node.id = 'fabMenu';
      containers.push(node);
    }
  }
  const requests = [];
  const scrolls = [];
  const base = pageText.match(/<base\s+href="([^"]+)"/);
  const context = vm.createContext({
    URL, location: { href: url.href },
    document: {
      baseURI: base ? new URL(base[1], url).href : url.href,
      createElement: tag => new Element(tag), createTextNode: text => new Element('#text', text),
      querySelectorAll: selector => containers.filter(node => `[data-fulbo-${node.tag}]` === selector),
      getElementById: id => containers.flatMap(all).find(node => node.id === id) || null,
      addEventListener: (type, listener) => { listeners[type] = listener; }
    },
    window: { scrollTo: value => scrolls.push(value) },
    fetch: async (url, options) => {
      requests.push({ url, options });
      return { ok: true, status: 200, json: async () => ({ test: true }) };
    }
  });
  vm.runInContext(configCode, context);
  vm.runInContext(dataCode, context);
  vm.runInContext(shellCode, context);
  return { context, containers, listeners, requests, scrolls };
}

const first = createPage(new URL('index.html', site), read('index.html'));
const config = first.context.Fulbo.config;
let navCount = 0, fabCount = 0, footerCount = 0, linkCount = 0;

const exists = relative => fs.existsSync(path.join(root, relative));
for (const [key, page] of Object.entries(config.routes)) {
  assert.ok(exists(page), `${key} route missing: ${page}`);
  const html = read(page);
  const url = new URL(page + (key === 'jugador' ? '?id=12' : ''), site);
  const { context, containers, listeners, scrolls } = createPage(url, html);
  assert.ok(html.includes('shared/config/site.js'), `${page}: config not loaded`);
  assert.ok(html.includes('shared/services/data.js'), `${page}: service not loaded`);
  assert.ok(html.includes('shared/components/shell.js'), `${page}: shell not loaded`);
  const nav = containers.find(node => node.tag === 'nav');
  if (nav) {
    navCount++;
    const variant = config.navigation[nav.dataset.fulboNav];
    assert.ok(variant, `${page}: unknown navigation variant`);
    const anchors = all(nav).filter(node => node.tag === 'a');
    assert.equal(anchors.length, variant.length, `${page}: wrong nav link count`);
    for (const [i, [route, label, active]] of variant.entries()) {
      const anchor = anchors[i];
      assert.equal(anchor.textContent, label, `${page}: wrong nav label`);
      assert.equal(anchor.classList.contains('active'), Boolean(active), `${page}: wrong active state`);
      if (route === 'current') assert.equal(anchor.href, url.href);
      else assert.equal(anchor.href, config.routes[route], `${page}: wrong route`);
      assert.ok(anchor.attrs['aria-label']);
      linkCount++;
    }
  }
  const fab = containers.find(node => node.tag === 'fab');
  if (fab) {
    fabCount++;
    assert.ok(html.includes('shared/scripts/boton.js'), `${page}: FAB controller missing`);
    assert.ok(config.floating[fab.dataset.fulboFab], `${page}: unknown floating variant`);
    const variant = config.floating[fab.dataset.fulboFab];
    const links = all(fab).filter(node => node.tag === 'a');
    assert.equal(links.length, variant.links.length);
    for (const [i, [route, label]] of variant.links.entries()) {
      assert.equal(links[i].href, config.routes[route]);
      assert.equal(links[i].textContent, label);
      linkCount++;
    }
    vm.runInContext(buttonCode, context);
    const button = context.document.getElementById('btnFabMain');
    const up = context.document.getElementById('btnScrollUp');
    button.onclick({ stopPropagation() {} });
    assert.equal(fab.classList.contains('open'), true);
    assert.equal(button.attrs['aria-expanded'], 'true');
    listeners.keydown({ key: 'Escape' });
    assert.equal(button.attrs['aria-expanded'], 'false');
    assert.equal(button.focused, true);
    button.onclick({ stopPropagation() {} });
    listeners.click({ target: new Element('outside') });
    assert.equal(fab.classList.contains('open'), false);
    up.onclick();
    assert.equal(scrolls[0].behavior, 'smooth');
  }
  const footer = containers.find(node => node.tag === 'footer');
  if (footer) {
    footerCount++;
    assert.ok(footer.textContent || footer.children.length, `${page}: empty footer`);
  }
}

// Validate the allowlist and both a root document URL and a nested <base>.
const knownMissing = new Set(['data/players/index.json', 'data/clasificacion_mundial.json']);
for (const relative of Object.values(config.datasets)) {
  assert.ok(exists(relative) || knownMissing.has(relative), `unknown dataset path: ${relative}`);
}
const nested = createPage(new URL('analytics/jugador.html?id=12', site), read('analytics/jugador.html'));
for (const page of [first, nested]) {
  const data = page.context.Fulbo.data;
  await data.request('standings', { fresh: true, cache: 'no-store' });
  const request = page.requests.at(-1);
  const requested = new URL(request.url);
  assert.equal(requested.pathname, '/fulbo-posiciones/data/posiciones.json');
  assert.match(requested.searchParams.get('v'), /^\d+$/);
  assert.equal(request.options.cache, 'no-store');
  await data.requestPlayer(12);
  assert.equal(page.requests.at(-1).url, new URL('data/players/12.json', site).href);
  assert.throws(() => data.requestPlayer('../private'), /inválido/);
  assert.throws(() => data.request('https://example.com/'), /desconocidos/);
  assert.throws(() => data.request('__proto__'), /desconocidos/);
  assert.equal((await data.json('texts')).test, true);
}

assert.match(read('editorial/noticias_oposicion.html'), /data-news-source="oppositionNews"/);
assert.match(read('editorial/noticias_oposicion.html'), /editorial\/scripts\/noticias\.js/);
assert.ok(config.navigation.home.some(item => item[0] === 'metricas'));
assert.equal(config.accessPlan.phase, 'open-launch');
assert.equal(config.accessPlan.profilePublication.current, 'open');
assert.equal(config.accessPlan.profilePublication.planned, 'members-public-profile');
assert.equal(config.accessPlan.features.playerStatistics.future, 'member-planned');
assert.equal(config.accessPlan.features.playerComparisons.future, 'member-candidate');
assert.equal(config.accessPlan.features.playerSynergy.future, 'member-candidate');
for (const feature of Object.values(config.accessPlan.features)) {
  assert.equal(feature.current, 'public');
  assert.ok(Object.isFrozen(feature));
}
console.log(`OK: ${Object.keys(config.routes).length} routes, ${navCount} navigation menus, ${fabCount} floating menus, ${footerCount} footers, ${linkCount} rendered links, public data service and shared news motor.`);
