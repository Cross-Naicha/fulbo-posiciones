// Public, non-secret configuration. All paths are relative to the Pages project root.
(() => {
  const Fulbo = globalThis.Fulbo ||= {};
  const routes = {
    home: 'index.html',
    copas: 'competicion/copas.html',
    historica: 'competicion/historica.html',
    fechas: 'competicion/fechas.html',
    metricas: 'analytics/metricas.html',
    jugadores: 'analytics/jugadores.html',
    jugador: 'analytics/jugador.html',
    combinaciones: 'analytics/combinaciones.html',
    mundial: 'entretenimiento/mundial/mundial.html',
    grupos: 'entretenimiento/mundial/grupos.html',
    partidosMundial: 'entretenimiento/mundial/partidos_mundial.html',
    prode: 'entretenimiento/mundial/prode.html',
    figuritas: 'entretenimiento/figuritas/figuritas.html',
    albums: 'entretenimiento/figuritas/albums.html',
    trading: 'entretenimiento/figuritas/trading.html',
    apuestas: 'entretenimiento/apuestas/apuestas.html',
    noticias: 'editorial/noticias.html',
    oposicion: 'editorial/noticias_oposicion.html',
    salon: 'editorial/salon.html',
    generador: 'administracion/generador.html',
    resultados: 'administracion/resultados.html',
    cargarResultados: 'administracion/cargar_resultados.html'
  };

  // [route, visible label, active]. The variants intentionally retain the existing menus.
  const navigation = {
    home: [['home', '🏠', true], ['copas', '🏆 COPAS'], ['metricas', '📈 METRICAS']],
    copas: [['home', '🏠'], ['copas', '🏆', true]],
    historica: [['home', '🏠 HOME'], ['salon', '👑 FAMA'], ['jugadores', '🏃🏻 PJS'], ['metricas', '📊 KPI'], ['historica', '📈', true]],
    jugador: [['home', '🏆 POS'], ['historica', '📊 HIS'], ['current', '🏃 JUG', true], ['copas', '🥇 COP'], ['salon', '👑 SDF']],
    jugadores: [['historica', '📈 REGISTRO'], ['salon', '👑 FAMA'], ['metricas', '📊 KPI'], ['jugadores', '🏃🏻', true]],
    metricas: [['historica', '📊 REGISTRO'], ['salon', '👑 FAMA'], ['jugadores', '🏃🏻 PJS'], ['metricas', '📈', true]],
    apuestas: [['metricas', 'KPI 📈'], ['copas', 'COPAS 🏆'], ['apuestas', '💰', true]],
    albums: [['home', '🏠'], ['figuritas', '🃏 FIGURITAS'], ['trading', '🔀 TRADING'], ['albums', '📇', true]],
    figuritas: [['home', '🏠'], ['albums', '📇 ALBUM'], ['trading', '🔀 TRADING'], ['figuritas', '🃏', true]],
    trading: [['home', '🏠'], ['figuritas', 'FIGURITAS 🃏'], ['albums', 'ALBÚM 📇'], ['trading', '🔀', true]],
    grupos: [['mundial', '🌎 MUNDIAL'], ['partidosMundial', '⚽ PARTIDOS'], ['grupos', '🫂', true]],
    mundial: [['home', '🏠'], ['grupos', '🫂 GRUPOS'], ['partidosMundial', '⚽ PARTIDOS'], ['prode', 'PRODE'], ['mundial', '🌎', true]],
    partidosMundial: [['home', '🏠'], ['mundial', '🌎 MUNDIAL'], ['grupos', '🫂 GRUPOS'], ['prode', 'PRODE'], ['partidosMundial', '⚽', true]],
    prode: [['home', 'Inicio'], ['mundial', 'Mundial'], ['partidosMundial', 'Partidos'], ['prode', 'Prode', true]],
    noticias: [['home', '🏠'], ['mundial', '🌎 MUNDIAL'], ['copas', '🏆 COPAS'], ['noticias', '📰', true]],
    salon: [['historica', '📈 REGISTRO'], ['jugadores', '🏃🏻 PJS'], ['metricas', '📊 KPI'], ['salon', '👑', true]],
    generador: [['mundial', '🌎 MUNDIAL'], ['copas', '🏆 COPAS'], ['generador', '🔢', true]]
  };

  const generator = ['generador', '🔢', 'Generador de equipos'];
  const news = ['noticias', '📰', 'Noticias'];
  const home = ['home', '🏠', 'Inicio'];
  const list = ['home', '📋', 'Inicio'];
  const floating = {
    home: { links: [generator, news] },
    general: { links: [generator, news, home] },
    list: { links: [generator, news, list] },
    editorial: { links: [generator, home] },
    generator: { links: [news, list] },
    prode: { scrollLabel: 'Arriba', links: [['generador', 'Gen', 'Generador de equipos'], ['noticias', 'News', 'Noticias'], ['home', 'Home', 'Inicio']] },
    salon: { titles: true, links: [generator, news, list] }
  };

  const routeLabels = {
    home: 'Inicio', copas: 'Copas', historica: 'Tabla histórica', fechas: 'Fechas',
    metricas: 'Métricas', jugadores: 'Jugadores', jugador: 'Perfil del jugador', current: 'Perfil del jugador',
    combinaciones: 'Combinaciones', mundial: 'Mundial', grupos: 'Grupos', partidosMundial: 'Partidos del Mundial',
    prode: 'Prode', figuritas: 'Figuritas', albums: 'Álbumes', trading: 'Intercambios', apuestas: 'Apuestas',
    noticias: 'Noticias', oposicion: 'Oposición', salon: 'Salón de la fama', generador: 'Generador de equipos',
    resultados: 'Resultados', cargarResultados: 'Cargar resultados'
  };

  // The database/export workflow still writes these files, so their paths are unchanged.
  const datasets = {
    standings: 'data/posiciones.json', lastFive: 'data/ultimos_5_todos.json', historical: 'data/posiciones_historicas.json',
    matches: 'data/partidos.json', dates: 'data/fechas.json', cups: 'data/copas.json', cupStandings: 'data/clasificacion_copas.json',
    streaks: 'data/rachas.json', combinations: 'data/combinaciones.json', playerDirectory: 'data/jugadores.json',
    playerIndex: 'data/players/index.json', playerList: 'data/lista_jugadores.json', teamNames: 'data/lista_equipos.json',
    news: 'data/noticias.json', oppositionNews: 'data/noticias_oposicion.json', texts: 'textos.json',
    worldStandings: 'data/clasificacion_mundial.json', worldCountries: 'data/paises_mundial.json', worldFixture: 'data/fixture_mundial.json',
    predictionResults: 'data/prode_results.json', cards: 'data/figuritas.json', albums: 'data/albums.json', packs: 'data/packs.json'
  };

  Fulbo.config = Object.freeze({
    routes: Object.freeze(routes), routeLabels: Object.freeze(routeLabels), navigation: Object.freeze(navigation),
    floating: Object.freeze(floating), datasets: Object.freeze(datasets),
    footer: Object.freeze({
      text: '2026 Liga de Fulbo · PROMIEDOS',
      legacyText: '2025 Liga de Fulbo · PROMIEDOS',
      prodeText: '2026 Liga de Fulbo - PROMIEDOS',
      adminText: '2026 Liga de Fulbo · ADMIN PANEL'
    }),
    // Product classification only, never a client-side authorization mechanism.
    // The open launch grants every player-facing feature public access.
    accessPlan: Object.freeze({
      phase: 'open-launch',
      profilePublication: Object.freeze({ current: 'open', planned: 'members-public-profile' }),
      features: Object.freeze({
        competition: Object.freeze({ current: 'public', future: 'public-planned' }),
        generalAnalytics: Object.freeze({ current: 'public', future: 'public-planned' }),
        playerDirectory: Object.freeze({ current: 'public', future: 'undecided' }),
        playerStatistics: Object.freeze({ current: 'public', future: 'member-planned' }),
        playerComparisons: Object.freeze({ current: 'public', future: 'member-candidate' }),
        playerSynergy: Object.freeze({ current: 'public', future: 'member-candidate' }),
        entertainment: Object.freeze({ current: 'public', future: 'undecided' }),
        editorial: Object.freeze({ current: 'public', future: 'undecided' })
      })
    })
  });
})();
