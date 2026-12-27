"""Regressions: test isolation, headless runs, game names and helper scripts."""
import tests  # noqa: F401  puts src/ on the path and isolates the run

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rpgrimoire import library
from tests import fixtures

ROOT = Path(__file__).resolve().parents[1]
PROBE = '''import os, tests
from rpgrimoire import config
for folder in (config.CONFIG_DIR, config.DATA_DIR, config.STATE_DIR, config.CACHE_DIR):
    print(folder)
print(os.environ.get('QT_QPA_PLATFORM', ''))
'''


def probe(env):
    """What a fresh test process started with `env` ends up using."""
    done = subprocess.run([sys.executable, '-c', PROBE], cwd=ROOT, env=env,
                          capture_output=True, text=True, check=True)
    return done.stdout.splitlines()


class Isolation(unittest.TestCase):
    def test_no_folder_of_the_user_is_used(self):
        with tempfile.TemporaryDirectory() as home:
            env = {**os.environ, 'HOME': home}
            for name in ('CONFIG', 'DATA', 'STATE', 'CACHE'):
                env[f'XDG_{name}_HOME'] = os.path.join(home, name.lower())
            folders = probe(env)[:4]
        self.assertEqual(len(folders), 4)
        for folder in folders:
            self.assertFalse(Path(folder).is_relative_to(home), folder)

    def test_no_display_selects_the_offscreen_platform(self):
        env = {k: v for k, v in os.environ.items()
               if k not in ('DISPLAY', 'WAYLAND_DISPLAY', 'QT_QPA_PLATFORM')}
        self.assertEqual(probe(env)[-1], 'offscreen')


class GameNames(unittest.TestCase):
    def scan(self, *parts):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixtures.rm2k(root.joinpath(*parts))
            return [g.name for g in library.scan_root(root, 4, 16384)]

    def test_a_data_wrapper_takes_the_parent_name(self):
        self.assertEqual(self.scan('Burial', 'data'), ['Burial'])

    def test_data_directly_in_the_library_keeps_its_name(self):
        self.assertEqual(self.scan('data'), ['data'])

    def test_other_folder_names_are_unchanged(self):
        self.assertEqual(self.scan('Series', 'Part_1'), ['Part 1'])


def load_smoke():
    spec = importlib.util.spec_from_file_location('smoke_games_under_test',
                                                  ROOT / 'tools' / 'smoke_games.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Scripts(unittest.TestCase):
    def test_smoke_reads_the_log_under_xdg_state_home(self):
        with patch.dict(os.environ, {'XDG_STATE_HOME': '/somewhere'}):
            smoke = load_smoke()
        self.assertEqual(smoke.STATE_LOG, Path('/somewhere/rpgrimoire/rpgrimoire.log'))

    def test_smoke_does_not_report_a_backup_nothing_creates(self):
        source = (ROOT / 'tools' / 'smoke_games.py').read_text(encoding='utf-8')
        self.assertNotIn('Video backup', source)

    def test_installer_requests_qt6_svg(self):
        source = (ROOT / 'install.sh').read_text(encoding='utf-8')
        command = source[source.index('sudo pacman -S --needed'):]
        self.assertIn(' qt6-svg ', command.splitlines()[0])


if __name__ == '__main__':
    unittest.main()
