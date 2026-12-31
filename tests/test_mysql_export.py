import json
from datetime import date
from decimal import Decimal
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import mysql_export as m

D = date(2026, 9, 23)
ROW = (1, 12, 1, '↑1', Decimal('9'), 'A', Decimal('3'), Decimal('3'), '+ 4', Decimal('0'), Decimal('0'), Decimal('1.00'))
RAW = {
    'standings': [ROW], 'historical': [ROW],
    'highlights': [('victorias', 1, 'A', Decimal(3), 14, D)],
    'matches': [(D, 'A, B VS. C, D', 2)],
    'combinations': [('GAN', 2, 'A', 'B', None, None, Decimal(2))],
    'ratings': [(1, 'A', 3, Decimal('1502.33'))], 'teams': [('Equipo A',)],
    'all_matches': [(D, 'Liga', 12, 'A VS. B', 2)],
    'last_five': [(1, 'A', D, 1, 'G')],
    'wins': [(1, D, D, 1, Decimal(3), 1, 0, 1)],
    'losses': [], 'presence': [], 'players': [(1, 'Nombre A', 'A')],
}


class Result:
    def __init__(self, rows): self.rows = rows
    def fetchall(self): return self.rows


class Cursor:
    def __init__(self, raw, actual):
        self.raw, self.actual = raw, actual
        self.closed = False
        self.executed = []
        self.called = []
        self.result = []

    def execute(self, query, args):
        self.executed.append((query, args))
        if 'WHERE competicion = %s' in query:
            self.result = [(D, 12)]
        elif query == 'SELECT DISTINCT fecha, fecha_comp FROM fulbo.v_actual':
            self.result = self.actual
        else:
            queries = {**m.QUERIES, **m.PROFILE_QUERIES}
            key = next(key for key, value in queries.items() if value == query)
            self.result = self.raw[key]

    def fetchall(self): return self.result
    def close(self): self.closed = True

    def callproc(self, name, args):
        self.called.append((name, args))
        if name == 'sp_ultimo_5': self.result = [(1, 'A', D, 'G')]
        elif name == 'sp_veces_total': self.result = [('A', 'B', -2)]
        elif name in ('sp_mejor_compañero', 'sp_peor_compañero'): self.result = [(2, 'B', 3)]
        else: self.result = [('B', 4)]

    def stored_results(self): return [Result(self.result)]


class Connection:
    def __init__(self, raw=None, actual=None):
        self.cur = Cursor(RAW if raw is None else raw, [(D, 12)] if actual is None else actual)
        self.rolled_back = False
        self.transaction = None
    def start_transaction(self, **kwargs): self.transaction = kwargs
    def cursor(self): return self.cur
    def rollback(self): self.rolled_back = True


class TestMySQLExport(unittest.TestCase):
    def test_public_shapes_match_existing_contract(self):
        files = m.build_public(RAW)
        self.assertEqual(len(files), 9)
        self.assertEqual(files['posiciones.json'][0]['PTS'], '9')
        self.assertEqual(files['posiciones.json'][0]['EFE'], '1.00')
        self.assertEqual(files['partidos.json'][D.isoformat()]['team_a'], ['A, B'])
        self.assertEqual(files['ultimos_5_todos.json']['1']['1'], {'date': D.isoformat(), 'situation': 'G'})
        self.assertEqual(files['lista_jugadores.json'][0][-1], 1502.33)
        self.assertEqual(files['todos_partidos.json'][0][0], D.isoformat())
        for name, candidate in files.items():
            current = json.loads((m.ROOT / 'data' / name).read_text(encoding='utf-8-sig'))
            self.assertIs(type(candidate), type(current), name)
            if isinstance(candidate, list) and candidate and current:
                self.assertIs(type(candidate[0]), type(current[0]), name)
                if isinstance(candidate[0], dict): self.assertEqual(set(candidate[0]), set(current[0]), name)
                else: self.assertEqual(len(candidate[0]), len(current[0]), name)

    def test_readonly_public_does_not_call_private_procedures(self):
        conn = Connection()
        files, manifest = m.collect(conn, 5, 'simulation')
        self.assertTrue(conn.transaction['readonly'])
        self.assertTrue(conn.transaction['consistent_snapshot'])
        self.assertTrue(conn.cur.closed and conn.rolled_back)
        self.assertEqual(conn.cur.called, [])
        self.assertTrue(all(query.startswith('SELECT') for query, _ in conn.cur.executed))
        self.assertFalse(manifest['publication_allowed'])
        self.assertFalse(manifest['profiles_included'])
        self.assertEqual(manifest['classification_declared'], 'simulation')
        self.assertEqual(manifest['latest_candidate_match'], D.isoformat())
        self.assertEqual(len(files), 9)

    def test_profiles_defaults_and_procedure_arguments(self):
        conn = Connection()
        files, manifest = m.collect(conn, 5, 'unverified', True)
        p = files['players/1.json']
        self.assertTrue(manifest['profiles_included'])
        self.assertEqual(p['winning_streak_statistics']['puntos acumulados'], 3)
        self.assertEqual(p['losses_streak_statistics']['extension'], 0)
        self.assertEqual(p['present_streak_statistics']['actual'], False)
        self.assertEqual(p['last_5'], {D.isoformat(): 'G'})
        self.assertEqual(p['balance_vs'], {'B': -2})
        self.assertEqual(conn.cur.called, [('sp_ultimo_5', ['Nombre A']), ('sp_veces_total', ['A']),
            ('sp_mejor_compañero', [1]), ('sp_peor_compañero', [1]), ('sp_veces_ganadas', ['Nombre A']),
            ('sp_veces_perdidas', ['Nombre A'])])
        empty = m.build_profiles({**RAW, 'wins': []}, conn.cur)['players/1.json']
        self.assertEqual(empty['winning_streak_statistics']['puntos acumulados'], 0)

    def test_mismatch_aborts_and_rolls_back(self):
        conn = Connection(actual=[(date(2025, 1, 1), 1)])
        with self.assertRaisesRegex(ValueError, 'v_actual no coincide'): m.collect(conn, 5, 'real')
        self.assertTrue(conn.cur.closed and conn.rolled_back)
        self.assertEqual(conn.cur.called, [])

    def test_old_four_column_view_and_duplicate_date_rejected(self):
        conn = Connection(raw={**RAW, 'last_five': [(1, 'A', D, 'G')]})
        with self.assertRaisesRegex(ValueError, '5 columnas'): m.collect(conn, 5, 'unverified')
        self.assertTrue(conn.cur.closed and conn.rolled_back)
        with self.assertRaisesRegex(ValueError, 'duplicado'):
            m.build_public({**RAW, 'matches': RAW['matches'] * 2})

    def test_preview_location_and_manifest(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(m.tempfile, 'gettempdir', return_value=tmp):
            out = m.preview(5, 'unverified', True, connection=Connection())
            self.assertNotIn(m.ROOT, out.parents)
            self.assertTrue((out / 'players/1.json').is_file())
            manifest = json.loads((out / 'manifest.json').read_text(encoding='utf-8'))
            self.assertIn('players/1.json', manifest['files'])
            self.assertFalse(manifest['publication_allowed'])
            self.assertNotEqual(out, m.preview(5, 'unverified', connection=Connection()))
        with patch.object(m.tempfile, 'gettempdir', return_value=str(m.ROOT)):
            with self.assertRaisesRegex(ValueError, 'dentro del sitio'): m.write_preview({}, {})


if __name__ == '__main__':
    unittest.main()
