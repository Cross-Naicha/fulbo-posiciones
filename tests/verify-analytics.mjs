// Exercise the Analytics landing page with the real local JSON snapshots, no browser/network.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const read = path => fs.readFileSync(new URL('../' + path, import.meta.url), 'utf8').replace(/^\uFEFF/, '');
const files = {standings: 'posiciones.json', matches: 'partidos.json', streaks: 'rachas.json', combinations: 'combinaciones.json'};
const fixtures = Object.fromEntries(Object.entries(files).map(([key, name]) => [key, JSON.parse(read('data/' + name))]));
class Element {
  constructor(tag) { this.tagName = tag; this.children = []; this.textContent = ''; this.listeners = {}; this.value = ''; this.disabled = false; }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children = items; if (this.tagName === 'select') this.value = items[0]?.value ?? ''; }
  addEventListener(name, cb) { this.listeners[name] = cb; }
  send(name) { this.listeners[name]?.(); }
}
class FakeOption extends Element { constructor(text, value) { super('option'); this.textContent = text; this.value = value; } }
async function harness(fail = []) {
  const ids = [...read('analytics/metricas.html').matchAll(/\bid="([^"]+)"/g)].map(m => m[1]);
  const elements = Object.fromEntries(ids.map(id => [id, new Element(['player-select','streak-filter','combo-type','combo-size'].includes(id) ? 'select' : 'div')]));
  elements['streak-filter'].value = 'all'; elements['combo-type'].value = 'GAN'; elements['combo-size'].value = 'all';
  const requests = [];
  const context = vm.createContext({
    document: {getElementById: id => elements[id], createElement: tag => new Element(tag)}, Option: FakeOption,
    Fulbo: {data: {json: async (key, options) => { requests.push(key); assert.equal(options.fresh, true); assert.equal(options.cache, 'no-store'); if (fail.includes(key)) throw new Error('offline'); return structuredClone(fixtures[key]); }}}
  });
  await vm.runInContext(read('analytics/scripts/metricas.js'), context);
  return {elements,requests};
}
const {elements: e, requests} = await harness();
assert.deepEqual(requests.sort(), Object.keys(files).sort());
assert.equal(e['kpi-round'].textContent, Math.max(...fixtures.standings.map(row => Number(row.F))));
assert.equal(e['kpi-players'].textContent, fixtures.standings.length);
assert.equal(e['kpi-matches'].textContent, Object.keys(fixtures.matches).length);
const latest = Object.keys(fixtures.matches).sort().at(-1);
assert.equal(e['kpi-last'].textContent, latest.split('-').reverse().join('/'));
assert.equal(e['player-select'].children.length, fixtures.standings.length + 1);
e['player-select'].value = String(fixtures.standings[0].ID); e['player-select'].send('change');
assert.equal(e['player-open'].disabled, false);
e['player-select'].value = '99999999'; e['player-select'].send('change');
assert.equal(e['player-open'].disabled, true);
assert.equal(e['streaks-list'].children.length, fixtures.streaks.length);
e['streak-filter'].value = 'losses'; e['streak-filter'].send('change');
assert.equal(e['streaks-list'].children.length, fixtures.streaks.filter(row => /derrota|sin ganar/i.test(row.racha)).length);
e['streak-filter'].value = 'absent'; e['streak-filter'].send('change');
assert.equal(e['streaks-list'].children.length, fixtures.streaks.filter(row => /ausente/i.test(row.racha)).length);
if (!e['streaks-list'].children.length) assert.match(e['streaks-status'].textContent, /No hay rachas/);
assert.ok(e['combos-list'].children.length <= 6);
assert.equal(e['combo-prev'].disabled, true);
if (!e['combo-next'].disabled) { e['combo-next'].send('click'); assert.match(e['combo-page'].textContent, /^2 de /); }
e['combo-type'].value = 'PER'; e['combo-size'].value = '2'; e['combo-size'].send('change');
assert.equal(e['combo-prev'].disabled, true);
assert.equal(e['combos-list'].children.length, Math.min(6, fixtures.combinations.filter(row => row[0] === 'PER' && row[1] === 2).length));
assert.equal(e['matches-list'].children.length, Math.min(6, Object.keys(fixtures.matches).length));
assert.equal(e['matches-list'].children[0].children[0].children[0].dateTime, latest);
const {elements: partial} = await harness(['standings','streaks']);
assert.match(partial['overview-status'].textContent, /Parte del resumen/);
assert.match(partial['player-status'].textContent, /No se pudo cargar/);
assert.match(partial['streaks-status'].textContent, /No se pudieron cargar/);
assert.equal(partial['kpi-matches'].textContent, Object.keys(fixtures.matches).length);
assert.equal(partial['matches-list'].children.length, Math.min(6, Object.keys(fixtures.matches).length));
const html = read('analytics/metricas.html');
for (const id of ['competicion','jugadores','rachas','combinaciones','partidos']) assert.ok(html.includes(`href="analytics/metricas.html#${id}"`));
assert.ok(!html.includes('shared/scripts/main.js'));
console.log('OK: analytics KPIs, player selector, streak filters, combination pagination, recent matches, partial failures.');
