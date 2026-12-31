"""Generate local, reviewable Fulbo datasets from a read-only SQLite snapshot.

The published data/ files are deliberately never written by this tool.
Only Python's standard library is required.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import re
import sqlite3
import tempfile
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREVIEW_ROOT = Path(tempfile.gettempdir()) / 'fulbo-previews'
POINTS = {'G': 3, 'E': 1, 'P': 0, 'A': 0}
SCHEMA_VERSION = 1
CLASSIFICATIONS = ('real', 'simulation', 'unverified')
CATALOG = ROOT / 'tools' / 'data_catalog.json'


class DataError(ValueError):
    """A source record cannot safely be used to generate an export."""


def require(condition, message):
    if not condition:
        raise DataError(message)


def iso_date(value):
    require(isinstance(value, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', value),
            f'Fecha ISO inválida: {value!r}')
    return date.fromisoformat(value).isoformat()


def source_digest(payload):
    stable = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(stable.encode('utf-8')).hexdigest()


def read_sqlite(source: Path, competition: int, season: str, classification: str, as_of=None):
    """Normalize the existing dashboard schema without modifying the database."""
    require(bool(re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', season)),
            'Temporada: usá un identificador como liga-invierno-2026.')
    require(type(competition) is int and competition > 0, 'ID de competición inválido.')
    require(classification in CLASSIFICATIONS, 'Clasificación de fuente inválida.')
    cutoff = iso_date(as_of) if as_of else None
    source = source.resolve()
    require(source.is_file(), f'La base no existe: {source}')
    conn = sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute('PRAGMA query_only = ON')
        conn.execute('BEGIN')
        coverage = dict(conn.execute(
            'SELECT MIN(fecha) AS first_date, MAX(fecha) AS last_date, COUNT(*) AS matches FROM reuniones'
        ).fetchone())
        catalog = [dict(row) for row in conn.execute('''
            SELECT competicion AS id, MIN(fecha) AS first_date, MAX(fecha) AS last_date,
                   COUNT(*) AS matches FROM reuniones GROUP BY competicion ORDER BY competicion
        ''')]
        raw_players = [dict(row) for row in conn.execute(
            'SELECT id_jugador, apodo, bot FROM jugadores ORDER BY id_jugador')]
        for p in raw_players:
            require(p['bot'] in (0, 1), f"Valor bot inválido para jugador {p['id_jugador']}")
        players = [{'id': p['id_jugador'], 'alias': p['apodo'], 'bot': bool(p['bot'])} for p in raw_players]
        query = '''SELECT id_reunion, fecha, equipo_1, equipo_2, resultado,
                          competicion, fecha_hist, fecha_comp
                   FROM reuniones WHERE competicion = ?'''
        args = [competition]
        if cutoff:
            query += ' AND fecha <= ?'
            args.append(cutoff)
        query += ' ORDER BY fecha_comp, fecha, id_reunion'
        selected = [dict(row) for row in conn.execute(query, args)]
        require(selected, f'No hay jornadas para competición {competition} en la fuente indicada.')
        selected_ids = {r['id_reunion'] for r in selected}
        participants = defaultdict(list)
        for a in conn.execute('SELECT reunion_id, jugador_id, equipo FROM actividad ORDER BY id_actividad'):
            if a['reunion_id'] in selected_ids:
                participants[a['reunion_id']].append(dict(a))
        matches = []
        for row in selected:
            mid = row['id_reunion']
            a, b = row['equipo_1'], row['equipo_2']
            require(a is not None and b is not None and a != b, f'Equipos inválidos en reunión {mid}.')
            team_a, team_b = [], []
            for participant in participants[mid]:
                require(participant['equipo'] in (a, b), f'Equipo ajeno a la reunión {mid}.')
                (team_a if participant['equipo'] == a else team_b).append(participant['jugador_id'])
            matches.append({'id': mid, 'date': row['fecha'], 'round': row['fecha_comp'],
                            'historical_round': row['fecha_hist'], 'team_a_id': a, 'team_b_id': b,
                            'team_a': team_a, 'team_b': team_b, 'goal_difference': row['resultado']})
    finally:
        conn.close()
    ledger = {
        'schema_version': SCHEMA_VERSION,
        'season': {'id': season, 'competition_id': competition, 'classification': classification,
                   'as_of': cutoff or matches[-1]['date']},
        'source': {'kind': 'sqlite_snapshot', 'file': source.name, 'coverage': coverage,
                   'competitions_available': catalog,
                   'sha256_of_selected_records': source_digest({'players': players, 'matches': matches})},
        'players': players, 'matches': matches,
    }
    validate_ledger(ledger)
    return ledger


def validate_ledger(ledger):
    require(ledger.get('schema_version') == SCHEMA_VERSION, 'Versión de datos no admitida.')
    season = ledger['season']
    require(isinstance(season.get('id'), str) and bool(re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', season['id'])),
            'Identificador de temporada inválido.')
    require(type(season.get('competition_id')) is int and season['competition_id'] > 0, 'ID de competición inválido.')
    require(season['classification'] in CLASSIFICATIONS, 'Clasificación inválida.')
    require(iso_date(season['as_of']) == season['as_of'], 'Corte de temporada inválido.')
    players = ledger['players']
    ids = [p['id'] for p in players]
    require(all(type(pid) is int and pid > 0 for pid in ids), 'ID de jugador inválido.')
    require(len(ids) == len(set(ids)), 'IDs de jugadores duplicados.')
    require(all(isinstance(p['alias'], str) and p['alias'].strip() for p in players), 'Apodo vacío.')
    require(all(type(p['bot']) is bool for p in players), 'El indicador bot debe ser booleano.')
    require(any(not p['bot'] for p in players), 'No hay jugadores reales en el padrón.')
    known = set(ids)
    matches = ledger['matches']
    require(bool(matches), 'No hay jornadas.')
    match_ids, dates, rounds = set(), set(), set()
    last_order = None
    for m in matches:
        mid = m['id']
        require(type(mid) is int and mid > 0 and mid not in match_ids, 'ID de reunión inválido o duplicado.')
        match_ids.add(mid)
        day = iso_date(m['date'])
        require(day <= season['as_of'], f'Jornada {mid} posterior al corte.')
        require(type(m['round']) is int and m['round'] > 0 and m['round'] not in rounds,
                f'Fecha de competición inválida o duplicada: {mid}.')
        rounds.add(m['round'])
        require(day not in dates, f'Hay más de una jornada en {day}; el JSON histórico por fecha no las distingue.')
        dates.add(day)
        order = (m['round'], day)
        require(last_order is None or (order[0] > last_order[0] and order[1] > last_order[1]),
                f'Fechas y jornadas fuera de orden en reunión {mid}.')
        last_order = order
        require(type(m['goal_difference']) is int and m['goal_difference'] >= 0,
                f'Resultado inválido ({mid}): la fuente heredada registra diferencia no negativa a favor del equipo 1.')
        require(m.get('team_a_id') != m.get('team_b_id') and m.get('team_a_id') is not None and m.get('team_b_id') is not None,
                f'Equipos inválidos en reunión {mid}.')
        a, b = m['team_a'], m['team_b']
        require(isinstance(a, list) and isinstance(b, list) and a and b, f'Equipo vacío en reunión {mid}.')
        require(all(type(pid) is int for pid in a + b), f'ID de participante inválido en reunión {mid}.')
        require(len(a + b) == len(set(a + b)), f'Jugador repetido en reunión {mid}.')
        require(set(a + b).issubset(known), f'Participante sin ID de padrón en reunión {mid}.')


def read_canonical(source):
    """Reproduce an export from a normalized record set, without querying a database again."""
    ledger = json.loads(Path(source).read_text(encoding='utf-8-sig'))
    validate_ledger(ledger)
    actual = source_digest({'players': ledger['players'], 'matches': ledger['matches']})
    require(actual == ledger['source'].get('sha256_of_selected_records'),
            'Los registros canónicos no coinciden con su huella. Reimportá la fuente original.')
    return ledger


def outcome(match, player_id):
    if player_id not in match['team_a'] and player_id not in match['team_b']:
        return 'A', 0
    difference = match['goal_difference']
    if difference == 0:
        return 'E', 0
    return ('G', difference) if player_id in match['team_a'] else ('P', -difference)


def totals(matches, player_id):
    results = [outcome(m, player_id) for m in matches]
    counts = Counter(status for status, _ in results)
    played = counts['G'] + counts['E'] + counts['P']
    points = counts['G'] * POINTS['G'] + counts['E'] * POINTS['E']
    effectiveness = float((Decimal(points) / Decimal(3 * played)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)) if played else 0.0
    return {'played': played, 'wins': counts['G'], 'draws': counts['E'], 'losses': counts['P'],
            'points': points, 'goal_difference': sum(dif for _, dif in results),
            'effectiveness': effectiveness}


def ranking(players, matches):
    rows = [(p, totals(matches, p['id'])) for p in players if not p['bot']]
    return sorted(rows, key=lambda row: (-row[1]['points'], -row[1]['played'],
                                         -row[1]['goal_difference'], row[0]['id']))


def signed(value):
    return f'+ {value}' if value > 0 else f'- {abs(value)}' if value < 0 else '0'


def standings(ledger):
    matches, players = ledger['matches'], ledger['players']
    previous = {p['id']: i for i, (p, _) in enumerate(ranking(players, matches[:-1]), 1)} if len(matches) > 1 else {}
    result = []
    for rank, (p, t) in enumerate(ranking(players, matches), 1):
        before = previous.get(p['id'], rank)
        delta = '↑' + str(before - rank) if before > rank else '↓' + str(rank - before) if before < rank else '-'
        result.append({'ID': p['id'], 'F': matches[-1]['round'], 'N': rank, 'Δ': delta,
                       'PTS': str(t['points']), 'JUG': p['alias'], 'J': str(t['played']),
                       'G': str(t['wins']), 'GOL': signed(t['goal_difference']), 'E': str(t['draws']),
                       'P': str(t['losses']), 'EFE': f"{t['effectiveness']:.2f}"})
    return result


def last_five(ledger):
    recent = list(reversed(ledger['matches'][-5:]))
    return {str(p['id']): {str(i): {'date': m['date'], 'situation': outcome(m, p['id'])[0]}
                          for i, m in enumerate(recent, 1)} for p in ledger['players'] if not p['bot']}


def match_reports(ledger):
    aliases = {p['id']: p['alias'] for p in ledger['players']}
    return {m['date']: {'team_a': [', '.join(aliases[pid] for pid in m['team_a'])],
                        'team_b': [', '.join(aliases[pid] for pid in m['team_b'])],
                        'balance': m['goal_difference']} for m in reversed(ledger['matches'])}


def streak(series, accepted):
    # Each series is chronological. The caller decides whether absences break the streak.
    groups, run = [], []
    for entry in series:
        if entry['result'] in accepted:
            run.append(entry)
        elif run:
            groups.append(run)
            run = []
    if run:
        groups.append(run)
    def details(group):
        if not group:
            return None
        return {'length': len(group), 'start': group[0]['date'], 'end': group[-1]['date'],
                'points': sum(POINTS[x['result']] for x in group)}
    return {'current': details(run), 'longest': details(max(groups, key=len)) if groups else None}


def individual_analytics(ledger):
    matches = ledger['matches']
    humans = {p['id']: p for p in ledger['players'] if not p['bot']}
    profiles = {}
    for pid, player in humans.items():
        results = [{'date': m['date'], 'result': outcome(m, pid)[0]} for m in matches]
        played_only = [x for x in results if x['result'] != 'A']
        relations = {'teammates': defaultdict(Counter), 'rivals': defaultdict(Counter)}
        for m in matches:
            result, _ = outcome(m, pid)
            if result == 'A':
                continue
            own, rival = (m['team_a'], m['team_b']) if pid in m['team_a'] else (m['team_b'], m['team_a'])
            for kind, others in [('teammates', own), ('rivals', rival)]:
                for other in others:
                    if other != pid and other in humans:
                        relations[kind][other][result] += 1
        def relationship_rows(counts):
            return {str(other): {'alias': humans[other]['alias'], 'played': sum(c.values()),
                                 'wins': c['G'], 'draws': c['E'], 'losses': c['P'],
                                 'balance': c['G'] - c['P']} for other, c in sorted(counts.items())}
        profiles[str(pid)] = {
            'id': pid, 'alias': player['alias'], 'totals': totals(matches, pid),
            'last_five': list(reversed(results[-5:])),
            'streaks': {'winning': streak(played_only, {'G'}), 'unbeaten': streak(played_only, {'G', 'E'}),
                        'losing': streak(played_only, {'P'}), 'winless': streak(played_only, {'P', 'E'}),
                        'attendance': streak(results, {'G', 'E', 'P'}), 'absence': streak(results, {'A'})},
            'teammates': relationship_rows(relations['teammates']), 'rivals': relationship_rows(relations['rivals'])
        }
    return {'schema_version': SCHEMA_VERSION, 'season': ledger['season'], 'players': profiles}


def combinations(ledger):
    humans = {p['id']: p['alias'] for p in ledger['players'] if not p['bot']}
    counts = Counter()
    for m in ledger['matches']:
        if not m['goal_difference']:
            continue
        for label, team in [('GAN', m['team_a']), ('PER', m['team_b'])]:
            real = sorted(pid for pid in team if pid in humans)
            for size in (2, 3, 4):
                for group in itertools.combinations(real, size):
                    counts[(label, group)] += 1
    rows = []
    for (label, group), count in sorted(counts.items(), key=lambda item: (item[0][0], len(item[0][1]), -item[1], item[0][1])):
        names = [humans[pid] for pid in group] + [None] * (4-len(group))
        rows.append([label, len(group), *names, count])
    return rows


def preview_exports(ledger):
    validate_ledger(ledger)
    return {'canonical.json': ledger, 'posiciones.json': standings(ledger),
            'ultimos_5_todos.json': last_five(ledger), 'partidos.json': match_reports(ledger),
            'combinaciones.json': combinations(ledger), 'analytics.json': individual_analytics(ledger)}


def write_preview(ledger, preview_root=PREVIEW_ROOT):
    exports = preview_exports(ledger)
    # Keep raw ledgers and individual stats outside both Git and the Live Server document root.
    allowed = PREVIEW_ROOT.resolve()
    preview_root = Path(preview_root).resolve()
    require(preview_root == allowed or allowed in preview_root.parents, 'La vista previa debe vivir bajo el directorio temporal fulbo-previews.')
    require(preview_root != ROOT and ROOT not in preview_root.parents, 'No se permite generar vistas previas dentro de la web.')
    preview_root.mkdir(parents=True, exist_ok=True)
    season = ledger['season']
    require(bool(re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', season['id'])), 'Identificador de temporada inválido.')
    output = Path(tempfile.mkdtemp(prefix=f"{season['id']}-{season['classification']}-", dir=preview_root))
    for name, content in exports.items():
        (output / name).write_text(json.dumps(content, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return output


def audit_published(data_dir=ROOT / 'data'):
    """Report, don't fix, existing exports. Keep datasets with different scopes independent."""
    read = lambda name: json.loads((data_dir / name).read_text(encoding='utf-8-sig'))
    findings, errors = [], []
    catalog = json.loads(CATALOG.read_text(encoding='utf-8'))
    registered_paths = [entry['path'] for entry in catalog['snapshots']]
    require(len(registered_paths) == len(set(registered_paths)), 'Rutas duplicadas en el catálogo.')
    for name in (entry['path'] for entry in catalog['snapshots'] if entry['format'] == 'standings'):
        try:
            rows = read(name)
            ids = set()
            for row in rows:
                pid = row['ID']
                require(pid not in ids, f'ID duplicado: {pid}')
                ids.add(pid)
                require(int(row['PTS']) == 3 * int(row['G']) + int(row['E']), f'Puntos inconsistentes (ID {pid})')
                require(int(row['J']) == int(row['G']) + int(row['E']) + int(row['P']), f'Partidos inconsistentes (ID {pid})')
            findings.append(f'{name}: {len(rows)} filas, fecha {sorted(set(r["F"] for r in rows))}; aritmética OK.')
        except (DataError, ValueError, KeyError, TypeError, OSError) as exc:
            errors.append(f'{name}: {exc}')
    try:
        reports = read('partidos.json')
        dates = sorted(iso_date(d) for d in reports)
        for day, match in reports.items():
            require(isinstance(match['team_a'], list) and isinstance(match['team_b'], list) and match['team_a'] and match['team_b'], f'Equipos inválidos {day}')
            require(type(match['balance']) is int, f'Balance inválido {day}')
        if dates:
            findings.append(f'partidos.json: {len(dates)} jornadas publicadas ({dates[0]} a {dates[-1]}).')
            recent = read('ultima_jornada.json')['fecha']
            if dates[-1] != recent:
                findings.append(f'AVISO: ultima_jornada.json declara {recent}; el último partido publicado es {dates[-1]}. Confirmar sus alcances antes de sincronizar.')
    except (DataError, ValueError, KeyError, TypeError, OSError) as exc:
        errors.append(f'partidos/ultima_jornada: {exc}')
    for name in (entry['path'] for entry in catalog['snapshots'] if entry['format'] == 'form'):
        try:
            form = read(name)
            for pid, entries in form.items():
                require(set(entries).issubset({'1', '2', '3', '4', '5'}), f'Índices de forma inválidos: {pid}')
                for entry in entries.values():
                    require(entry['situation'] in ('G', 'E', 'P', 'A', 'N'), f'Resultado desconocido: {pid}')
                    if entry.get('date'):
                        iso_date(entry['date'])
            findings.append(f'{name}: {len(form)} jugadores, formato OK.')
        except (DataError, ValueError, KeyError, TypeError, OSError) as exc:
            errors.append(f'{name}: {exc}')
    return findings, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('audit', help='Validar los JSON publicados sin modificarlos.')
    preview = commands.add_parser('preview', help='Importar una competición SQLite y generar una vista previa privada.')
    preview.add_argument('--source', required=True, type=Path)
    preview.add_argument('--competition', required=True, type=int)
    preview.add_argument('--season', required=True, help='Identificador explícito de temporada.')
    preview.add_argument('--classification', required=True, choices=CLASSIFICATIONS, help='Declaración explícita de procedencia; no se infiere.')
    preview.add_argument('--as-of', help='Corte ISO AAAA-MM-DD optativo.')
    rebuild = commands.add_parser('rebuild', help='Regenerar salidas desde un canonical.json con huella válida.')
    rebuild.add_argument('--ledger', required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.command == 'audit':
            findings, errors = audit_published()
            for line in findings:
                print(line)
            for line in errors:
                print('ERROR:', line)
            print('Sin escrituras en data/.')
            return 1 if errors else 0
        ledger = (read_canonical(args.ledger) if args.command == 'rebuild' else
                  read_sqlite(args.source, args.competition, args.season, args.classification, args.as_of))
        output = write_preview(ledger)
        published = json.loads((ROOT / 'data/partidos.json').read_text(encoding='utf-8-sig'))
        cutoff = ledger['matches'][-1]['date']
        print(f"Competición {ledger['season']['competition_id']}: {len(ledger['matches'])} jornadas; última: {cutoff}.")
        if published and cutoff < max(published):
            print(f'AVISO: la selección termina antes del último partido publicado ({max(published)}). No reemplazar la web con esta vista previa.')
        print(f'Vista previa local fuera del repositorio: {output}')
        print('La base de origen y los JSON publicados no se modificaron.')
        return 0
    except (DataError, sqlite3.Error, OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
