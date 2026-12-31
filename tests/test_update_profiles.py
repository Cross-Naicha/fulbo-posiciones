"""Isolated tests for the open launch and future profile publication allowlist."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import mysql_export as mysql, update_profiles as profiles, update_web as web


class ProfilePublicationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.data = self.base / 'data'
        self.target = self.data / 'players'
        self.target.mkdir(parents=True)
        patcher = patch.object(mysql.tempfile, 'gettempdir', return_value=str(self.base))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.files = {}
        for name in mysql.PUBLIC_FILES:
            raw = (mysql.ROOT / 'data' / name).read_bytes()
            (self.data / name).write_bytes(raw)
            self.files[name] = web.read_json_bytes(raw)
        self.active = {f"{row['ID']}.json" for row in self.files['posiciones.json']}
        self.first = min(self.active, key=lambda n: int(n[:-5]))
        for name in self.active:
            path = mysql.ROOT / 'data' / 'players' / name
            raw = path.read_bytes()
            (self.target / name).write_bytes(raw)
            self.files[f'players/{name}'] = web.read_json_bytes(raw)
        self.historical = '9999.json'
        (self.target / self.historical).write_text('{"legacy": true}', encoding='utf-8')
        (self.target / 'index.json').write_text('[]', encoding='utf-8')
        self.members = self.base / 'members.json'
        self.members.write_text(json.dumps({'active_player_ids': [int(self.first[:-5]), 9999]}), encoding='utf-8')

    def candidate(self, files=None, **overrides):
        files = self.files if files is None else files
        metadata = {'source': 'MySQL (vistas/procedimientos existentes)', 'classification_declared': 'real',
                    'competition_declared': 5, 'profiles_included': True,
                    'declared_competition_dates_not_in_view': [], 'publication_allowed': False,
                    'latest_candidate_match': max(files['partidos.json'])}
        metadata.update(overrides)
        return mysql.write_preview(files, metadata)

    def review(self, mode='open', directory=None, **kwargs):
        return profiles.review(directory or self.candidate(), mode, data_dir=self.data, **kwargs)

    def test_open_keeps_historical_and_publishes_updates(self):
        files = deepcopy(self.files)
        files[f'players/{self.first}']['last_5']['2000-01-01'] = 'G'
        plan = self.review(directory=self.candidate(files))
        self.assertFalse(plan['removals'])
        self.assertEqual(plan['preserved'], {self.historical})
        self.assertEqual(set(plan['updates']), {self.first})
        backup = profiles.apply_reviewed(plan)
        self.assertTrue((backup / self.first).is_file())
        self.assertTrue((self.target / self.historical).is_file())

    def test_open_restores_missing_active_profile(self):
        (self.target / self.first).unlink()
        plan = self.review()
        self.assertIn(self.first, plan['updates'])
        profiles.apply_reviewed(plan)
        self.assertTrue((self.target / self.first).is_file())

    def test_members_publish_only_allowlisted_and_backup_removals(self):
        plan = self.review('members', members_file=self.members)
        self.assertEqual(plan['approved'], {self.first, self.historical})
        self.assertEqual(plan['removals'], self.active - {self.first})
        backup = profiles.apply_reviewed(plan)
        self.assertEqual({f.name for f in self.target.glob('*.json')}, {self.first, self.historical, 'index.json'})
        self.assertEqual({f.name for f in backup.glob('*.json')}, plan['removals'] | {'backup_manifest.json'})
        # All general data, including the standings of every player, stays unchanged.
        for n in mysql.PUBLIC_FILES:
            self.assertEqual(web.read_json_bytes((self.data/n).read_bytes()), self.files[n])

    def test_reject_invalid_membership_and_unapproved_empty_list(self):
        with self.assertRaisesRegex(ValueError, 'fuera del repositorio'):
            profiles.membership_ids(mysql.ROOT / 'data' / 'players' / self.first)
        self.members.write_text('{"active_player_ids": []}', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Lista vacía'):
            self.review('members', members_file=self.members)
        plan = self.review('members', members_file=self.members, allow_empty=True)
        self.assertEqual(plan['removals'], self.active | {self.historical})
        self.members.write_text('{"active_player_ids": [1234567]}', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'sin perfil conocido'):
            self.review('members', members_file=self.members)

    def test_refuse_mismatch_simulated_and_tampered_candidates(self):
        with self.assertRaisesRegex(ValueError, 'MySQL real'):
            self.review(directory=self.candidate(classification_declared='simulation'))
        directory = self.candidate()
        (directory/'players'/self.first).write_text('{}', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'modificado'):
            self.review(directory=directory)
        files = deepcopy(self.files)
        files['posiciones.json'][0]['PTS'] = '900'
        with self.assertRaisesRegex(ValueError, 'actualizá primero'):
            self.review(directory=self.candidate(files))

    def test_membership_change_aborts_before_mutation(self):
        plan = self.review('members', members_file=self.members)
        self.members.write_text(json.dumps({'active_player_ids': [9999]}), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'cambiaron desde la revisión'):
            profiles.apply_reviewed(plan)
        self.assertEqual({p.name for p in self.target.glob('*.json')}, self.active | {self.historical, 'index.json'})

    def test_rollback_successful_write_if_second_write_fails(self):
        names = sorted(self.active)[:2]
        files = deepcopy(self.files)
        for name in names: files[f'players/{name}']['last_5']['2000-01-01'] = 'G'
        plan = self.review(directory=self.candidate(files))
        previous = {n: (self.target/n).read_bytes() for n in names}
        replace = web.atomic_replace
        def fail(path, value):
            if path.name == names[1]: raise OSError('simulated failure')
            replace(path, value)
        with patch.object(web, 'atomic_replace', side_effect=fail):
            with self.assertRaisesRegex(RuntimeError, 'Cambios restaurados'):
                profiles.apply_reviewed(plan)
        self.assertEqual({n: (self.target/n).read_bytes() for n in names}, previous)


if __name__ == '__main__':
    unittest.main()
