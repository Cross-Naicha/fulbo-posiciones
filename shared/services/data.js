// Shared reads of current public static data. Remote writes (JSONBin) stay in their modules.
(() => {
  const Fulbo = globalThis.Fulbo;
  const { datasets } = Fulbo.config;

  function requestPath(relativePath, { fresh = false, cache } = {}) {
    const root = new URL('./', document.baseURI);
    const url = new URL(relativePath, root);
    if (url.origin !== root.origin || !url.pathname.startsWith(root.pathname)) {
      throw new Error('Ruta de datos fuera del proyecto');
    }
    if (fresh) url.searchParams.set('v', String(Date.now()));
    return fetch(url.href, cache === undefined ? undefined : { cache });
  }

  function request(dataset, options) {
    if (!Object.hasOwn(datasets, dataset)) throw new Error(`Datos desconocidos: ${dataset}`);
    return requestPath(datasets[dataset], options);
  }

  async function json(dataset, options) {
    const response = await request(dataset, options);
    if (!response.ok) throw new Error(`HTTP ${response.status} al cargar ${datasets[dataset]}`);
    return response.json();
  }

  // This is the seam for the future authenticated statistics API. Until a backend exists,
  // these files remain public and this function is NOT an access-control check.
  function requestPlayer(id, options) {
    const value = String(id);
    if (!/^\d+$/.test(value)) throw new Error('ID de jugador inválido.');
    return requestPath(`data/players/${value}.json`, options);
  }

  Fulbo.data = Object.freeze({ request, json, requestPlayer });
})();
