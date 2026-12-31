// Analytics landing page. Uses only the existing public JSON contracts via Fulbo.data.
(() => {
  'use strict';
  const byId = id => document.getElementById(id);
  const text = (id, value) => { const node = byId(id); if (node) node.textContent = value; };
  const node = (tag, cls, value) => {
    const item = document.createElement(tag);
    if (cls) item.className = cls;
    if (value !== undefined) item.textContent = String(value);
    return item;
  };
  const read = dataset => Fulbo.data.json(dataset, { fresh: true, cache: 'no-store' });
  const pageSize = 6;
  const state = { streaks: [], combos: [], comboPage: 0 };
  const dateLabel = iso => /^\d{4}-\d{2}-\d{2}$/.test(iso) ? iso.split('-').reverse().join('/') : '—';
  const isDate = date => /^\d{4}-\d{2}-\d{2}$/.test(date) && Number.isFinite(Date.parse(date));
  const finite = value => value !== null && value !== '' && Number.isFinite(Number(value));

  async function loadStandings() {
    const list = byId('player-select'), button = byId('player-open');
    try {
      const rows = await read('standings');
      if (!Array.isArray(rows)) throw new Error('Invalid standings');
      const players = rows.filter(row => row && /^[1-9]\d*$/.test(String(row.ID)) && typeof row.JUG === 'string');
      const ids = new Set(players.map(row => String(row.ID)));
      const rounds = players.map(row => row.F).filter(finite).map(Number);
      text('kpi-round', rounds.length ? Math.max(...rounds) : '—');
      text('kpi-players', ids.size);
      list.replaceChildren(new Option('Elegí un jugador', ''));
      const added = new Set();
      for (const row of players.slice().sort((a, b) => a.JUG.localeCompare(b.JUG, 'es'))) {
        if (added.has(String(row.ID))) continue;
        added.add(String(row.ID));
        list.append(new Option(row.JUG, String(row.ID)));
      }
      list.disabled = !ids.size;
      button.disabled = true;
      list.addEventListener('change', () => { button.disabled = !ids.has(list.value); });
      if (!ids.size) text('player-status', 'No hay jugadores en la tabla actual.');
      return true;
    } catch (error) {
      list.replaceChildren(new Option('No disponible', ''));
      text('player-status', 'No se pudo cargar la lista. Consultá el directorio de jugadores.');
      return false;
    }
  }

  function streakMatches(item, filter) {
    const type = String(item.racha || '').toLowerCase();
    switch (filter) {
      case 'wins': return type.includes('victoria') || type.includes('invicto') || type.includes('sin perder');
      case 'losses': return type.includes('derrota') || type.includes('sin ganar');
      case 'present': return type.includes('presente');
      case 'absent': return type.includes('ausente');
      case 'relationship': return type.includes('paternidad');
      default: return true;
    }
  }

  function rankRow(name, detail, value, unit, tone = '') {
    const li = node('li', 'analytics-rank-row');
    const description = node('div', 'analytics-rank-main');
    description.append(node('div', 'analytics-rank-name', name), node('span', 'analytics-rank-desc', detail));
    const measure = node('div', `analytics-rank-value ${tone}`, value);
    measure.append(node('small', '', unit));
    li.append(description, measure);
    return li;
  }

  function renderStreaks() {
    const filter = byId('streak-filter').value;
    const rows = state.streaks.filter(row => streakMatches(row, filter)).sort((a, b) => Number(b.extension) - Number(a.extension));
    const list = byId('streaks-list');
    list.replaceChildren();
    text('streak-count', `${rows.length} ${rows.length === 1 ? 'racha' : 'rachas'}`);
    text('streaks-status', rows.length ? '' : 'No hay rachas para este filtro.');
    for (const row of rows) {
      const tone = streakMatches(row, 'wins') ? 'analytics-positive' : streakMatches(row, 'losses') ? 'analytics-negative' : 'analytics-neutral';
      const detail = [row.racha, finite(row.dias) ? `${row.dias} días transcurridos` : '', row.inicio ? `desde ${dateLabel(row.inicio)}` : ''].filter(Boolean).join(' · ');
      list.append(rankRow(row.jugador, detail, row.extension, 'extensión', tone));
    }
  }

  async function loadStreaks() {
    try {
      const rows = await read('streaks');
      if (!Array.isArray(rows)) throw new Error('Invalid streaks');
      state.streaks = rows.filter(row => row && typeof row.jugador === 'string' && typeof row.racha === 'string' && finite(row.extension));
      byId('streak-filter').disabled = false;
      byId('streak-filter').addEventListener('change', renderStreaks);
      renderStreaks();
    } catch {
      text('streaks-status', 'No se pudieron cargar las rachas.');
    }
  }

  function renderCombos() {
    const tipo = byId('combo-type').value, size = byId('combo-size').value;
    const rows = state.combos.filter(row => row[0] === tipo && (size === 'all' || String(row[1]) === size))
      .sort((a, b) => Number(b[6]) - Number(a[6]));
    const pages = Math.ceil(rows.length / pageSize);
    state.comboPage = Math.max(0, Math.min(state.comboPage, pages - 1));
    const list = byId('combos-list');
    list.replaceChildren();
    text('comb-status', rows.length ? '' : 'No hay combinaciones para este filtro.');
    for (const row of rows.slice(state.comboPage * pageSize, (state.comboPage + 1) * pageSize)) {
      const names = row.slice(2, 2 + Number(row[1])).filter(name => typeof name === 'string' && name.trim());
      const wins = tipo === 'GAN';
      const count = Number(row[6]);
      list.append(rankRow(names.join(' + '), `${row[1]} jugadores`, count,
        wins ? (count === 1 ? 'victoria' : 'victorias') : (count === 1 ? 'derrota' : 'derrotas'),
        wins ? 'analytics-positive' : 'analytics-negative'));
    }
    byId('combo-pagination').hidden = pages <= 1;
    text('combo-page', pages ? `${state.comboPage + 1} de ${pages}` : '');
    byId('combo-prev').disabled = state.comboPage <= 0;
    byId('combo-next').disabled = state.comboPage >= pages - 1;
  }

  async function loadCombos() {
    try {
      const rows = await read('combinations');
      if (!Array.isArray(rows)) throw new Error('Invalid combinations');
      state.combos = rows.filter(row => Array.isArray(row) && ['GAN', 'PER'].includes(row[0]) && Number.isInteger(Number(row[1])) && Number(row[1]) >= 2 && Number(row[1]) <= 4 && finite(row[6]));
      const sizes = [...new Set(state.combos.map(row => Number(row[1])))].sort((a,b) => a-b);
      const select = byId('combo-size');
      select.replaceChildren(new Option('Cualquier cantidad', 'all'));
      for (const size of sizes) select.append(new Option(String(size), String(size)));
      for (const control of [byId('combo-type'), select]) {
        control.disabled = false;
        control.addEventListener('change', () => { state.comboPage = 0; renderCombos(); });
      }
      byId('combo-prev').addEventListener('click', () => { state.comboPage--; renderCombos(); });
      byId('combo-next').addEventListener('click', () => { state.comboPage++; renderCombos(); });
      renderCombos();
    } catch {
      text('comb-status', 'No se pudieron cargar las combinaciones.');
    }
  }

  function matchResult(balance) {
    if (!finite(balance)) return 'Diferencia no disponible';
    if (Number(balance) === 0) return 'Empate';
    const delta = Math.abs(Number(balance));
    // The SQL dataset stores goal difference, not the final score.
    return `Equipo ${Number(balance) > 0 ? 'A' : 'B'} por ${delta} ${delta === 1 ? 'gol' : 'goles'}`;
  }

  function matchCard(date, item) {
    const article = node('article', 'analytics-match');
    const header = node('div', 'analytics-match-header');
    const time = node('time', '', dateLabel(date));
    time.dateTime = date;
    header.append(time, node('span', 'analytics-match-result', matchResult(item.balance)));
    article.append(header);
    for (const [label, team] of [['Equipo A',item.team_a], ['Equipo B',item.team_b]]) {
      const row = node('div', 'analytics-match-team');
      row.append(node('strong','',label), node('p','',Array.isArray(team) ? team.join(', ') : 'No disponible'));
      article.append(row);
    }
    return article;
  }

  async function loadMatches() {
    try {
      const data = await read('matches');
      if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error('Invalid matches');
      const rows = Object.entries(data).filter(([date, item]) => isDate(date) && item && typeof item === 'object').sort(([a],[b]) => b.localeCompare(a));
      text('kpi-matches', rows.length);
      text('kpi-last', rows.length ? dateLabel(rows[0][0]) : '—');
      text('kpi-match-note', rows.length ? matchResult(rows[0][1].balance) : 'Sin resultados publicados');
      text('matches-status', rows.length ? '' : 'No hay partidos registrados.');
      const list = byId('matches-list');
      list.replaceChildren(...rows.slice(0, 6).map(([date, item]) => matchCard(date, item)));
      return true;
    } catch {
      text('matches-status', 'No se pudo cargar el historial de partidos.');
      return false;
    }
  }

  // One request per dataset. A failure in one panel never blocks the others.
  const overview = Promise.all([loadStandings(), loadMatches()]).then(results => {
    text('overview-status', results.every(Boolean) ? '' : 'Parte del resumen no está disponible.');
  });
  return Promise.all([overview, loadStreaks(), loadCombos()]);
})();
