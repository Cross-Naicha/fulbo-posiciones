import copy
import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools import data_pipeline as pipeline


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / 'fixture.db'
        with sqlite3.connect(self.db) as db:
            db.executescript('''
                CREATE TABLE jugadores (id_jugador INTEGER PRIMARY KEY, apodo TEXT, bot INTEGER);
                CREATE TABLE reuniones (id_reunion INTEGER PRIMARY KEY, fecha TEXT, equipo_1 INTEGER,
                    equipo_2 INTEGER, resultado INTEGER, competicion INTEGER, fecha_hist INTEGER, fecha_comp INTEGER);
                CREATE TABLE actividad (id_actividad INTEGER PRIMARY KEY, jugador_id INTEGER, reunion_id INTEGER, equipo INTEGER);
            ''')
            db.executemany('INSERT INTO jugadores VALUES (?, ?, ?)',
                           [(1, 'Uno', 0), (2, 'Dos', 0), (3, 'Tres', 0), (4, 'Cuatro', 0), (5, 'Bot', 1), (6, 'Bot', 1)])
            games = [
                (1, '2026-06-01', 11, 12, 2, 3, 2, 1, [1, 2, 5], [3, 4, 6]),
                (2, '2026-06-08', 21, 22, 0, 3, 3, 2, [1, 3, 5], [2, 4, 6]),
                (3, '2026-06-15', 31, 32, 3, 3, 4, 3, [2, 3, 5], [1, 6]),
                (4, '2025-11-01', 41, 42, 9, 2, 1, 1, [1, 4], [2, 3]),
            ]
            for *record, a, b in games:
                db.execute('INSERT INTO reuniones VALUES (?, ?, ?, ?, ?, ?, ?, ?)', record)
                mid, _, team_a, team_b, *_ = record
                for team, players in [(team_a, a), (team_b, b)]:
                    db.executemany('INSERT INTO actividad (jugador_id, reunion_id, equipo) VALUES (?, ?, ?)',
                                   [(pid, mid, team) for pid in players])
        db.close()

    def ledger(self, **kwargs):
        return pipeline.read_sqlite(self.db, 3, 'temporada-prueba', 'simulation', **kwargs)

    def test_read_only_season_and_canonical_source(self):
        before = hashlib.sha256(self.db.read_bytes()).digest()
        ledger = self.ledger()
        self.assertEqual([m['id'] for m in ledger['matches']], [1, 2, 3])
        self.assertEqual(ledger['season']['competition_id'], 3)
        self.assertEqual(ledger['season']['classification'], 'simulation')
        self.assertEqual(ledger['source']['coverage']['matches'], 4)
        self.assertTrue(ledger['source']['sha256_of_selected_records'])
        self.assertEqual(before, hashlib.sha256(self.db.read_bytes()).digest())
        self.assertEqual(len(self.ledger(as_of='2026-06-08')['matches']), 2)
        with self.assertRaises(pipeline.DataError):
            pipeline.read_sqlite(self.db, 99, 'inexistente', 'unverified')

    def test_standings_and_tie_breaks(self):
        table = pipeline.standings(self.ledger())
        self.assertEqual([r['ID'] for r in table], [2, 3, 1, 4])
        self.assertEqual(table[0]['PTS'], '7')
        self.assertEqual(table[0]['GOL'], '+ 5')
        self.assertEqual(table[0]['EFE'], '0.78')
        self.assertEqual(table[1]['PTS'], table[2]['PTS'])
        self.assertEqual(table[1]['J'], table[2]['J'])
        self.assertEqual(table[1]['GOL'], '+ 1')
        self.assertEqual(table[2]['GOL'], '- 1')
        self.assertEqual(table[3]['J'], '2')
        self.assertEqual(table[3]['PTS'], '1')
        # Source scoring uses ROUND(..., 2): half-up, not Python's bankers' rounding.
        eight = [{'team_a': [1], 'team_b': [2], 'goal_difference': 1}] + [
            {'team_a': [2], 'team_b': [1], 'goal_difference': 1} for _ in range(7)]
        self.assertEqual(pipeline.totals(eight, 1)['effectiveness'], 0.13)

    def test_form_matches_combinations_and_individual_analytics(self):
        ledger = self.ledger()
        outputs = pipeline.preview_exports(ledger)
        self.assertEqual(set(outputs), {'canonical.json', 'posiciones.json', 'ultimos_5_todos.json', 'partidos.json', 'combinaciones.json', 'analytics.json'})
        self.assertEqual(outputs['ultimos_5_todos.json']['4']['1']['situation'], 'A')
        self.assertEqual(outputs['partidos.json']['2026-06-15']['balance'], 3)
        self.assertEqual(outputs['partidos.json']['2026-06-15']['team_a'], ['Dos, Tres, Bot'])
        self.assertEqual(outputs['partidos.json']['2026-06-08']['balance'], 0)
        self.assertIn(['GAN', 2, 'Uno', 'Dos', None, None, 1], outputs['combinaciones.json'])
        analytics = outputs['analytics.json']['players']
        self.assertNotIn('5', analytics)
        self.assertEqual(analytics['2']['streaks']['unbeaten']['current']['length'], 3)
        self.assertEqual(analytics['4']['streaks']['attendance']['longest']['length'], 2)
        self.assertEqual(analytics['4']['streaks']['absence']['current']['length'], 1)
        self.assertEqual(analytics['1']['rivals']['3']['balance'], 0)
        self.assertEqual(analytics['1']['rivals']['3']['played'], 2)
        self.assertEqual(analytics['1']['teammates']['3']['draws'], 1)
        self.assertEqual(outputs, pipeline.preview_exports(ledger))

    def test_invalid_records_and_safe_output_boundary(self):
        ledger = self.ledger()
        for fields in ({'goal_difference': -1}, {'team_a': [2, 2]}, {'team_b': [99]}, {'date': '2026-06-01'}):
            bad = copy.deepcopy(ledger)
            bad['matches'][-1].update(fields)
            with self.assertRaises(pipeline.DataError):
                pipeline.preview_exports(bad)
        with self.assertRaises(pipeline.DataError):
            pipeline.write_preview(ledger, self.db.parent)
        with self.assertRaises(pipeline.DataError):
            pipeline.read_sqlite(self.db, 3, '../unsafe', 'simulation')

    def test_rebuild_from_canonical_snapshot(self):
        ledger = self.ledger()
        file = self.db.with_name('canonical.json')
        file.write_text(json.dumps(ledger), encoding='utf-8')
        self.assertEqual(pipeline.preview_exports(pipeline.read_canonical(file)), pipeline.preview_exports(ledger))
        ledger['matches'][0]['goal_difference'] += 1
        file.write_text(json.dumps(ledger), encoding='utf-8')
        with self.assertRaises(pipeline.DataError):
            pipeline.read_canonical(file)

    def test_current_exports_audit(self):
        findings, errors = pipeline.audit_published()
        self.assertTrue(findings)
        self.assertEqual(errors, [])


if __name__ == '__main__':
    unittest.main()
