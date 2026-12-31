import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = file => fs.readFileSync(new URL('../' + file, import.meta.url), 'utf8');
const blocks = Object.fromEntries(['summary', 'streaks', 'last5', 'balance', 'partners'].map(id => {
  const section = {hidden: false};
  return ['#' + id, {section, closest: sel => sel === 'section' ? section : null,
    replaceChildren(...children) { this.children = children; }}];
}));
const headers = {'player-name': {}, subtitle: {}};
let response = {status: 404, ok: false};
let errors = 0;
const context = vm.createContext({
  URLSearchParams, location: {search: '?id=1'},
  document: {querySelector: sel => blocks[sel], getElementById: id => headers[id], createElement: () => ({})},
  Fulbo: {data: {requestPlayer: async () => response}},
  console: {error() { errors++; }}
});
await vm.runInContext(read('analytics/scripts/jugador.js'), context);
assert.equal(headers.subtitle.textContent, 'Perfil no publicado');
assert.match(blocks['#summary'].children[0].textContent, /no tiene un perfil estadístico publicado/);
for (const id of ['streaks', 'last5', 'balance', 'partners']) assert.equal(blocks['#' + id].section.hidden, true);
assert.equal(errors, 0);
response = {status: 200, ok: true, json: async () => ({basic_statistics: {puntos: 21}})};
assert.equal((await vm.runInContext('loadById("1")', context)).basic_statistics.puntos, 21);
response = {status: 503, ok: false};
await assert.rejects(vm.runInContext('loadById("1")', context), /No se pudieron cargar/);

// Profiles must never fall back to an obsolete cache if the network is unavailable.
const handlers = {};
let cacheReads = 0;
const sw = vm.createContext({URL, Response: {error: () => 'network-error'},
  self: {registration: {scope: 'https://example.test/fulbo/'}, addEventListener: (name, fn) => handlers[name] = fn},
  fetch: async () => { throw new Error('offline'); },
  caches: {match: async () => { cacheReads++; return 'old-cache'; }}
});
vm.runInContext(read('sw.js'), sw);
const request = url => {
  let result;
  handlers.fetch({request: {method: 'GET', url}, respondWith: value => {result = value;}});
  return result;
};
assert.equal(await request('https://example.test/fulbo/data/players/1.json'), 'network-error');
assert.equal(cacheReads, 0);
assert.equal(await request('https://example.test/fulbo/index.html'), 'old-cache');
assert.equal(cacheReads, 1);
console.log('OK: profile availability, neutral missing state, network-only individual profiles.');
