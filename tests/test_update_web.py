"""Tests exercise promotion only inside an isolated temporary data directory."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import mysql_export as mysql, update_web as web


class PromotionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.dest = self.base / 'data'
        self.dest.mkdir()
        self.patcher = patch.object(mysql.tempfile, 'gettempdir', return_value=str(self.base))
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self.files = {}
        for name in mysql.PUBLIC_FILES:
            bytes_ = (mysql.ROOT / 'data' / name).read_bytes()
            (self.dest / name).write_bytes(bytes_)
            self.files[name] = web.read_json_bytes(bytes_)
        (self.dest / 'players').mkdir()
        (self.dest / 'players' / '1.json').write_text('{"private": true}', encoding='utf-8')
        self.latest = max(self.files['partidos.json'])

    def preview(self, files=None, **overrides):
        files = self.files if files is None else files
        meta = {'source': 'MySQL (vistas/procedimientos existentes)', 'competition_declared': 5,
                'classification_declared': 'real', 'profiles_included': False,
                'publication_allowed': False, 'current_view_dates': [self.latest],
                'declared_competition_dates_not_in_view': [],
                'latest_candidate_match': max(files['partidos.json'])}
        meta.update(overrides)
        return mysql.write_preview(files, meta)

    def modified_rachas(self):
        files = deepcopy(self.files)
        files['rachas.json'][0]['dias'] += 1
        return files

    def test_identical_and_readonly_review(self):
        current = {n: (self.dest/n).read_bytes() for n in mysql.PUBLIC_FILES}
        plan = web.review(self.preview(), self.dest)
        self.assertEqual(plan['replacements'], {})
        self.assertEqual(current, {n: (self.dest/n).read_bytes() for n in mysql.PUBLIC_FILES})
        self.assertIsNone(web.apply_reviewed(plan))

    def test_apply_only_changed_with_backup_and_keep_profiles(self):
        profile = (self.dest/'players/1.json').read_bytes()
        original = (self.dest/'rachas.json').read_bytes()
        plan = web.review(self.preview(self.modified_rachas()), self.dest)
        self.assertEqual(set(plan['replacements']), {'rachas.json'})
        backup = web.apply_reviewed(plan)
        self.assertEqual((backup/'rachas.json').read_bytes(), original)
        self.assertTrue((backup/'backup_manifest.json').is_file())
        self.assertEqual(web.read_json_bytes((self.dest/'rachas.json').read_bytes()), self.modified_rachas()['rachas.json'])
        self.assertEqual((self.dest/'players/1.json').read_bytes(), profile)

    def test_reject_unverified_private_and_changed_hash(self):
        with self.assertRaisesRegex(ValueError, 'reales'):
            web.review(self.preview(classification_declared='unverified'), self.dest)
        with self.assertRaisesRegex(ValueError, 'reales'):
            web.review(self.preview(classification_declared='simulation'), self.dest)
        with self.assertRaisesRegex(ValueError, 'ningún perfil'):
            web.review(self.preview({**self.files, 'players/1.json': {}}, profiles_included=True), self.dest)
        directory = self.preview()
        (directory/'rachas.json').write_text('[]', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'modificado'):
            web.review(directory, self.dest)

    def test_prevent_removed_dates_and_require_explicit_corrections(self):
        files = deepcopy(self.files); first = min(files['partidos.json']); del files['partidos.json'][first]
        with self.assertRaisesRegex(ValueError, 'perderían'):
            web.review(self.preview(files), self.dest)
        files = deepcopy(self.files); files['partidos.json'][first]['balance'] += 1
        plan = web.review(self.preview(files), self.dest)
        self.assertEqual(plan['corrected_dates'], [first])
        with self.assertRaisesRegex(ValueError, 'correcciones'):
            web.apply_reviewed(plan)
        backup = web.apply_reviewed(plan, allow_match_corrections=True)
        self.assertTrue((backup/'partidos.json').is_file())

    def test_abort_when_current_changes_after_review(self):
        plan = web.review(self.preview(self.modified_rachas()), self.dest)
        old = (self.dest/'lista_equipos.json').read_bytes()
        (self.dest/'lista_equipos.json').write_bytes(old + b' ')
        with self.assertRaisesRegex(ValueError, 'cambiaron desde la revisión'):
            web.apply_reviewed(plan)
        self.assertEqual(web.read_json_bytes((self.dest/'rachas.json').read_bytes()), self.files['rachas.json'])

    def test_rollback_failed_replacement(self):
        files = self.modified_rachas(); files['lista_equipos.json'].append(['Prueba'])
        plan = web.review(self.preview(files), self.dest)
        original = (self.dest/'rachas.json').read_bytes()
        real_replace = web.atomic_replace
        def fail_second(path, content):
            if path.name == 'lista_equipos.json': raise OSError('simulated failure')
            real_replace(path, content)
        with patch.object(web, 'atomic_replace', side_effect=fail_second):
            with self.assertRaisesRegex(RuntimeError, 'restauraron'):
                web.apply_reviewed(plan)
        self.assertEqual((self.dest/'rachas.json').read_bytes(), original)
        self.assertEqual(web.read_json_bytes((self.dest/'lista_equipos.json').read_bytes()), self.files['lista_equipos.json'])

    def test_refuse_incomplete_scope(self):
        with self.assertRaisesRegex(ValueError, 'fuera de v_actual'):
            web.review(self.preview(declared_competition_dates_not_in_view=['2026-10-01']), self.dest)
        with self.assertRaisesRegex(ValueError, 'No todas las jornadas'):
            web.review(self.preview(current_view_dates=['2026-10-01']), self.dest)


if __name__ == '__main__':
    unittest.main()
