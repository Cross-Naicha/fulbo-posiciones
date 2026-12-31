
const CACHE_NAME = "chiquiliga-shared-v2";

// Paths are relative to the GitHub Pages project, not to the domain root.
const urlsToCache = [
  "./",
  "./index.html",
  "./shared/styles/style.css",
  "./shared/styles/boton.css",
  "./shared/config/site.js",
  "./shared/services/data.js",
  "./shared/components/shell.js",
  "./shared/scripts/main.js",
  "./shared/scripts/boton.js",
  "./shared/scripts/textos.js",
  "./shared/scripts/final.js",
  "./shared/scripts/timer.js",
  "./shared/scripts/fuegos.js",
  "./data/posiciones.json",
  "./data/ultimos_5_todos.json",
  "./data/partidos.json",
  "./textos.json"
];

self.addEventListener("install", event => {
  event.waitUntil(caches.open(CACHE_NAME).then(cache => cache.addAll(urlsToCache)));
});

self.addEventListener("activate", event => {
  event.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(names
      .filter(name => name.startsWith("chiquiliga-") && name !== CACHE_NAME)
      .map(name => caches.delete(name)));
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", event => {
  const request = event.request;
  const url = new URL(request.url);
  const scope = new URL(self.registration.scope);

  // Never handle remote services (JSONBin, WhatsApp, CDNs) or writes here.
  if (request.method !== "GET" || url.origin !== scope.origin ||
      !url.pathname.startsWith(scope.pathname)) return;

  // Prefer fresh content after deploying to Pages; fall back to the app shell.
  event.respondWith(fetch(request).catch(async () => {
    const cached = await caches.match(request);
    return cached || Response.error();
  }));
});
