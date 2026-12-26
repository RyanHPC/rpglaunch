"""The move from the old "rpglaunch" folders. Fake XDG folders only: the
program runs in a subprocess whose HOME and XDG variables point at a
temporary directory, so nothing of the person running the tests is touched."""
import hashlib
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import tests
from rpgrimoire import config, migrate
from tests import fixtures as fx

ROOT = Path(__file__).resolve().parents[1]
KINDS = {'config': 'XDG_CONFIG_HOME', 'data': 'XDG_DATA_HOME',
         'state': 'XDG_STATE_HOME', 'cache': 'XDG_CACHE_HOME'}


def snapshot(root):
    """Every file and link below `root`: {relative name: content or target}."""
    found = {}
    for folder, dirs, files in os.walk(root):
        for name in dirs + files:
            path = Path(folder) / name
            rel = str(path.relative_to(root))
            if path.is_symlink():
                found[rel] = ('link', os.readlink(path))
            elif path.is_file():
                found[rel] = ('file', path.read_bytes())
    return found


def payloads(root):
    """The contents of every regular file, wherever it now is. The log is left
    out: the move appends a line to it (its history is checked separately)."""
    return sorted(hashlib.sha1(value).hexdigest()
                  for name, (kind, value) in snapshot(root).items()
                  if kind == 'file' and not name.endswith('.log'))


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.home = self.tmp / 'home'
        self.games = self.home / 'Games' / 'RPG'
        self.base = {kind: self.tmp / 'xdg' / kind for kind in KINDS}
        for folder in (self.games, *self.base.values()):
            folder.mkdir(parents=True)

    def old(self, kind):
        return self.base[kind] / 'rpglaunch'

    def new(self, kind):
        return self.base[kind] / 'rpgrimoire'

    def put(self, path, content=b'x'):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode())
        return path

    def env(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith('XDG_')}
        env.update({var: str(self.base[kind]) for kind, var in KINDS.items()})
        env.update(HOME=str(self.home), PYTHONPATH=str(ROOT / 'src'))
        return env

    def run_app(self, *argv):
        return subprocess.run([sys.executable, '-m', 'rpgrimoire', *(argv or ('list',))],
                              capture_output=True, text=True, env=self.env(),
                              cwd=str(self.tmp), timeout=60)

    def old_install(self):
        """What a real user of rpglaunch has on disk. Returns the game."""
        game = fx.rmvxace(self.games / 'My Game')
        self.put(game / 'Save01.rvdata2', b'progress')
        gid = hashlib.sha1(str(game.resolve()).encode()).hexdigest()[:12]
        data, conf, cache = self.old('data'), self.old('config'), self.old('cache')
        cover = self.put(cache / 'covers' / f'{gid}.png', b'\x89PNG cover')
        own_cover = self.put(data / 'my art' / 'custom.png', b'\x89PNG own')
        self.put(data / 'library.json', json.dumps({'version': 1, 'games': [
            {'gid': gid, 'path': str(game), 'name': 'My Game', 'engine': 'rmvxace',
             'alias': 'Kept alias', 'favorite': True, 'play_count': 7,
             'memo': f'note about {data}/runners', 'cover': str(cover)},
            {'gid': 'bbbbbbbbbbbb', 'path': str(self.games / 'gone'), 'name': 'Unplugged',
             'engine': 'rmxp', 'cover': str(own_cover)}]}))
        self.put(data / 'ignored.json', '{"games": []}')
        self.put(data / 'runners' / 'mkxpz.AppImage', b'#!/bin/sh\n').chmod(0o755)
        self.put(data / 'rtp' / 'xp' / 'Graphics' / 'a.png', b'rtp')
        self.put(data / 'appdata' / gid / 'save.dat', b'appdata save')
        self.put(data / 'nwjs-mv-profiles' / gid / 'Local Storage' / 'db', b'mv save')
        self.put(data / f'save-backup-{gid}-1' / 'saves' / 'Save01.rvdata2', b'backup')
        prefix = data / 'wineprefix'
        self.put(prefix / 'user.reg', str(prefix))
        self.put(prefix / 'drive_c' / 'save.sav', b'wine save')
        (prefix / 'dosdevices').mkdir()
        (prefix / 'dosdevices' / 'c:').symlink_to('../drive_c')
        (prefix / 'absolute').symlink_to(prefix / 'drive_c')
        self.put(conf / 'config.json', json.dumps({
            'library_paths': [str(self.games)],
            'soundfont': str(data / 'sf' / 'bank.sf2'),
            'wine': {'prefix': str(data / 'wineprefix')},
            'runner_paths': {'mkxpz': str(data / 'runners' / 'mkxpz.AppImage')},
            'profiles': {gid: {'args': f'--dir={data}/runners', 'env': {
                'PATH_EXTRA': f'/usr/bin:{data}/runners'}}},
            'ui': {'cover_w': 222, 'language': 'pt-BR'}}))
        self.put(conf / 'symbol.png', b'my symbol')
        self.put(self.old('state') / 'rpglaunch.log', 'old history\n')
        self.put(cache / 'audio' / 'v1' / 'rpgl_abc.wav', b'RIFF')
        return game, gid

    def json(self, path):
        return json.loads(path.read_text())

    def assert_moved(self, kind):
        self.assertTrue(self.new(kind).is_dir() and not self.new(kind).is_symlink(), kind)
        self.assertEqual(os.readlink(self.old(kind)), 'rpgrimoire', kind)

    def assert_untouched(self, result, before):
        self.assertEqual(snapshot(self.tmp / 'xdg'), before)
        self.assertIn('not moved', result.stderr)
        self.assertIn('still in use', result.stderr)


class FreshRename(Base):
    def test_everything_arrives_and_nothing_is_lost(self):
        game, gid = self.old_install()
        before = payloads(self.tmp / 'xdg')
        result = self.run_app('list', '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('was moved from "rpglaunch"', result.stderr)
        self.assertNotIn('warning', result.stderr)
        for kind in KINDS:
            self.assert_moved(kind)
        # Every byte is still there (the rewritten JSON files keep a copy).
        after = payloads(self.tmp / 'xdg')
        for digest in before:
            self.assertIn(digest, after)
        rows = {r['name']: r for r in json.loads(result.stdout)}
        mine = rows['My Game']
        self.assertEqual((mine['gid'], mine['alias'], mine['favorite'], mine['play_count']),
                         (gid, 'Kept alias', True, 7))
        self.assertEqual(mine['cover'], str(self.new('cache') / 'covers' / f'{gid}.png'))
        self.assertEqual(rows['Unplugged']['cover'],
                         str(self.new('data') / 'my art' / 'custom.png'))
        # The user's own text is not a path and stays as written.
        self.assertIn(str(self.old('data')), mine['memo'])
        cfg = self.json(self.new('config') / 'config.json')
        data = str(self.new('data'))
        self.assertEqual(cfg['wine']['prefix'], data + '/wineprefix')
        self.assertEqual(cfg['soundfont'], data + '/sf/bank.sf2')
        self.assertEqual(cfg['runner_paths']['mkxpz'], data + '/runners/mkxpz.AppImage')
        self.assertEqual(cfg['profiles'][gid]['args'], f'--dir={data}/runners')
        self.assertEqual(cfg['profiles'][gid]['env']['PATH_EXTRA'], f'/usr/bin:{data}/runners')
        self.assertEqual(cfg['library_paths'], [str(self.games)])
        self.assertEqual(cfg['ui'], {'cover_w': 222, 'language': 'pt-BR'})
        self.assertEqual((self.new('config') / 'symbol.png').read_bytes(), b'my symbol')
        self.assertTrue(os.access(self.new('data') / 'runners' / 'mkxpz.AppImage', os.X_OK))
        self.assertEqual((self.new('data') / 'nwjs-mv-profiles' / gid / 'Local Storage' / 'db')
                         .read_bytes(), b'mv save')
        # Links inside the wineprefix and old absolute paths still resolve.
        prefix = self.new('data') / 'wineprefix'
        for link in (prefix / 'dosdevices' / 'c:', prefix / 'absolute',
                     self.old('data') / 'wineprefix' / 'dosdevices' / 'c:'):
            self.assertEqual((link / 'save.sav').read_bytes(), b'wine save')
        self.assertIn('old history', (self.new('state') / 'rpgrimoire.log').read_text())
        self.assertTrue((self.new('cache') / 'audio' / 'v1' / 'rpgrimoire_abc.wav').is_file())
        self.assertEqual((game / 'Save01.rvdata2').read_bytes(), b'progress')
        for kind in KINDS:
            self.assertTrue((self.new(kind) / migrate.DONE).exists())
            self.assertFalse((self.new(kind) / migrate.PENDING).exists())

    def test_second_start_changes_nothing(self):
        self.old_install()
        self.run_app()
        before = snapshot(self.tmp / 'xdg')
        result = self.run_app()
        self.assertEqual(result.stderr, '')
        self.assertEqual(snapshot(self.tmp / 'xdg'), before)

    def test_fresh_user_gets_only_new_folders(self):
        result = self.run_app()
        self.assertEqual(result.stderr, '')
        self.assertFalse(os.path.lexists(self.old('config')))
        self.assertTrue((self.new('config') / 'config.json').is_file())

    def test_default_xdg_folders_and_tilde_paths(self):
        self.base = {'config': self.home / '.config', 'data': self.home / '.local/share',
                     'state': self.home / '.local/state', 'cache': self.home / '.cache'}
        self.put(self.old('config') / 'config.json', json.dumps(
            {'runner_paths': {'nwjs': '~/.local/share/rpglaunch/runners/nwjs/nw'}}))
        self.put(self.old('data') / 'library.json', '{"games": []}')
        env = {k: v for k, v in self.env().items() if not k.startswith('XDG_')}
        result = subprocess.run([sys.executable, '-m', 'rpgrimoire', 'list'], env=env,
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.json(self.new('config') / 'config.json')['runner_paths']['nwjs'],
                         '~/.local/share/rpgrimoire/runners/nwjs/nw')

    def test_linked_config_folder_of_a_dotfiles_manager(self):
        real = self.tmp / 'xdg' / 'dotfiles'
        self.put(real / 'config.json', '{"scan_max_depth": 7}')
        self.old('config').symlink_to('../dotfiles')
        self.run_app()
        self.assertEqual(os.readlink(self.new('config')), '../dotfiles')
        self.assertEqual(os.readlink(self.old('config')), 'rpgrimoire')
        self.assertEqual(self.json(real / 'config.json')['scan_max_depth'], 7)

    def test_game_stored_inside_the_data_folder_keeps_its_records(self):
        game = fx.rmxp(self.old('data') / 'games' / 'Inside')
        gid = hashlib.sha1(str(game.resolve()).encode()).hexdigest()[:12]
        self.put(self.old('data') / 'library.json', json.dumps({'games': [
            {'gid': gid, 'path': str(game), 'name': 'Inside', 'engine': 'rmxp',
             'favorite': True, 'cover': str(self.old('cache') / 'covers' / f'{gid}.png')}]}))
        self.put(self.old('cache') / 'covers' / f'{gid}.png', b'c')
        self.put(self.old('data') / 'appdata' / gid / 's', b'save')
        self.put(self.old('config') / 'config.json', json.dumps(
            {'profiles': {gid: {'args': '-x'}}, 'library_paths': [str(game.parent)]}))
        self.assertEqual(self.run_app('scan').returncode, 0)
        rows = self.json(self.new('data') / 'library.json')['games']
        self.assertEqual(len(rows), 1, rows)
        new_gid = rows[0]['gid']
        self.assertNotEqual(new_gid, gid)
        self.assertTrue(rows[0]['favorite'])
        self.assertTrue(Path(rows[0]['cover']).is_file())
        self.assertEqual((self.new('data') / 'appdata' / new_gid / 's').read_bytes(), b'save')
        self.assertIn(new_gid, self.json(self.new('config') / 'config.json')['profiles'])

    def test_deleting_the_new_folder_starts_over(self):
        self.old_install()
        self.run_app()
        import shutil
        for kind in KINDS:
            shutil.rmtree(self.new(kind))
        result = self.run_app()
        self.assertEqual((result.returncode, result.stderr), (0, ''))
        self.assertTrue((self.new('config') / 'config.json').is_file())


class BothFoldersExist(Base):
    def test_only_what_is_missing_is_moved(self):
        """install.sh tells the user to put mkxp-z in the new runners folder."""
        _, gid = self.old_install()
        self.put(self.new('data') / 'runners' / 'other.AppImage', b'new runner')
        (self.new('config')).mkdir()
        before = payloads(self.tmp / 'xdg')
        result = self.run_app('list', '--json')
        self.assertIn('was moved', result.stderr)
        self.assertNotIn('warning', result.stderr)
        self.assertEqual(len(json.loads(result.stdout)), 2)
        for kind in KINDS:
            self.assert_moved(kind)
        runners = self.new('data') / 'runners'
        self.assertEqual(sorted(p.name for p in runners.iterdir()),
                         ['mkxpz.AppImage', 'other.AppImage'])
        after = payloads(self.tmp / 'xdg')
        for digest in before:
            self.assertIn(digest, after)

    def test_different_libraries_stop_everything(self):
        self.old_install()
        self.put(self.new('data') / 'library.json', '{"games": []}')
        before = snapshot(self.tmp / 'xdg')
        result = self.run_app('list', '--json')
        self.assert_untouched(result, before)
        self.assertIn('library.json', result.stderr)
        self.assertEqual(len(json.loads(result.stdout)), 2)     # the old library

    def test_different_saves_stop_everything(self):
        _, gid = self.old_install()
        self.put(self.new('data') / 'appdata' / gid / 'save.dat', b'another save')
        before = snapshot(self.tmp / 'xdg')
        result = self.run_app()
        self.assert_untouched(result, before)
        self.assertIn(f'appdata/{gid}/save.dat', result.stderr)

    def test_the_old_folders_stay_fully_usable(self):
        game, gid = self.old_install()
        nwjs = self.put(self.old('data') / 'runners' / 'nwjs' / 'nw', b'#!/bin/sh\n')
        nwjs.chmod(0o755)
        self.put(self.new('config') / 'config.json', '{}')
        self.assertEqual(self.run_app('set-runner', 'My Game', 'wine').returncode, 0)
        rows = self.json(self.old('data') / 'library.json')['games']
        self.assertEqual({r['gid']: r.get('runner_override') for r in rows}[gid], 'wine')
        self.assertEqual(self.json(self.new('config') / 'config.json'), {})
        self.assertFalse(os.path.lexists(self.new('data')))
        doctor = self.run_app('doctor')
        self.assertIn(str(self.old('config') / 'config.json'), doctor.stdout)
        self.assertIn(str(self.old('state') / 'rpglaunch.log'), doctor.stdout)
        self.assertIn('problem: your data was not moved', doctor.stdout)
        self.assertIn(str(nwjs), doctor.stdout)                 # runners are found too

    def test_after_the_conflict_is_resolved_the_move_happens(self):
        self.old_install()
        stray = self.put(self.new('data') / 'library.json', '{"games": []}')
        self.run_app()
        stray.rename(self.tmp / 'put-aside.json')
        result = self.run_app('list', '--json')
        self.assertIn('was moved', result.stderr)
        self.assertEqual(len(json.loads(result.stdout)), 2)

    def test_identical_copies_are_kept_aside(self):
        self.old_install()
        self.put(self.new('config') / 'symbol.png', b'my symbol')
        self.run_app()
        self.assert_moved('config')
        aside = self.base['config'] / 'rpglaunch.before-rename'
        self.assertEqual((aside / 'symbol.png').read_bytes(), b'my symbol')

    def test_cache_differences_do_not_stop_the_move(self):
        _, gid = self.old_install()
        self.put(self.new('cache') / 'covers' / f'{gid}.png', b'newer cover')
        result = self.run_app()
        self.assertIn('was moved', result.stderr)
        self.assertEqual((self.new('cache') / 'covers' / f'{gid}.png').read_bytes(), b'newer cover')
        self.assertEqual((self.base['cache'] / 'rpglaunch.before-rename' / 'covers' / f'{gid}.png')
                         .read_bytes(), b'\x89PNG cover')

    def test_old_folder_that_reappears_is_ignored_with_a_warning(self):
        self.old_install()
        self.run_app()
        self.old('config').unlink()
        self.put(self.old('config') / 'config.json', '{"scan_max_depth": 1}')
        result = self.run_app()
        self.assertIn('exists again and is ignored', result.stderr)
        self.assertNotIn('scan_max_depth": 1', (self.new('config') / 'config.json').read_text())


class Failures(Base):
    """Run in this process, with failures injected into the file system calls."""

    def setUp(self):
        super().setUp()
        saved = {name: getattr(config, name) for name in
                 ('CONFIG_DIR', 'DATA_DIR', 'STATE_DIR', 'CACHE_DIR')}
        self.addCleanup(lambda: config.use_dirs(*saved.values()))
        config.use_dirs(*(self.new(k) for k in KINDS))
        home = patch.object(Path, 'home', return_value=self.home)
        home.start()
        self.addCleanup(home.stop)

    def test_a_failure_at_every_step_is_undone(self):
        self.old_install()
        self.put(self.new('data') / 'runners' / 'other', b'o')      # exercises the merge
        before = snapshot(self.tmp / 'xdg')
        real_rename, real_link = os.rename, os.symlink
        for fail_at in range(1, 100):
            config.use_dirs(*(self.new(k) for k in KINDS))
            count = [0]

            def breaking(real):
                def call(*args, **kwargs):
                    count[0] += 1
                    if count[0] == fail_at:
                        raise OSError(28, 'No space left on device')
                    return real(*args, **kwargs)
                return call

            with patch.object(os, 'rename', breaking(real_rename)), \
                    patch.object(os, 'symlink', breaking(real_link)):
                notes, warnings = migrate.run()
            if count[0] < fail_at:
                break                                   # no step left to break
            if notes or 'retried' in warnings[0]:
                # Past the point of no return: the next start finishes it.
                for kind in KINDS:
                    self.assert_moved(kind)
                config.use_dirs(*(self.new(k) for k in KINDS))
                self.assertEqual(migrate.run()[1], [])
                break
            self.assertTrue(warnings, fail_at)
            self.assertEqual(snapshot(self.tmp / 'xdg'), before, fail_at)
            self.assertEqual(config.DATA_DIR, self.old('data'))
            self.assertEqual(config.LOG_FILE, self.old('state') / 'rpglaunch.log')
            self.assertEqual(config.DEFAULTS['wine']['prefix'], str(self.old('data') / 'wineprefix'))
        self.assertGreater(fail_at, 10)

    def test_interruption_by_ctrl_c_is_undone(self):
        self.old_install()
        before = snapshot(self.tmp / 'xdg')
        with patch.object(os, 'symlink', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                migrate.run()
        self.assertEqual(snapshot(self.tmp / 'xdg'), before)

    def test_read_only_parent(self):
        if os.geteuid() == 0:
            self.skipTest('root ignores file permissions')
        self.old_install()
        before = snapshot(self.tmp / 'xdg')
        os.chmod(self.base['data'], 0o500)
        self.addCleanup(os.chmod, self.base['data'], 0o700)
        notes, warnings = migrate.run()
        self.assertEqual(notes, [])
        self.assertIn('not moved', warnings[0])
        self.assertEqual(snapshot(self.tmp / 'xdg'), before)

    def test_unmounted_disk_behind_the_old_folder(self):
        self.old('data').symlink_to('/nonexistent/disk/rpglaunch')
        notes, warnings = migrate.run()
        self.assertIn('not mounted', warnings[0])
        self.assertEqual(config.DATA_DIR, self.old('data'))
        self.assertFalse(os.path.lexists(self.new('data')))

    def test_killed_halfway_is_finished_by_the_next_start(self):
        """Stop the process for good (no rollback) after each step."""
        class Killed(BaseException):
            pass

        _, gid = self.old_install()
        self.put(self.new('data') / 'runners' / 'other', b'o')
        import shutil
        pristine = self.tmp / 'pristine'
        shutil.copytree(self.tmp / 'xdg', pristine, symlinks=True)
        real = {name: getattr(os, name) for name in ('rename', 'symlink', 'rmdir')}
        for die_after in range(1, 100):
            shutil.rmtree(self.tmp / 'xdg')
            shutil.copytree(pristine, self.tmp / 'xdg', symlinks=True)
            config.use_dirs(*(self.new(k) for k in KINDS))
            count = [0]

            def dying(call):
                def wrapped(*args, **kwargs):
                    call(*args, **kwargs)
                    count[0] += 1
                    if count[0] == die_after:
                        raise Killed
                return wrapped

            try:
                with patch.object(migrate._Journal, 'rollback', lambda self: []), \
                        patch.multiple(os, **{n: dying(c) for n, c in real.items()}):
                    migrate.run()
            except Killed:
                pass
            if count[0] < die_after:
                break
            config.use_dirs(*(self.new(k) for k in KINDS))
            notes, warnings = migrate.run()
            self.assertEqual(warnings, [], die_after)
            for kind in KINDS:
                self.assert_moved(kind)
            cfg = self.json(self.new('config') / 'config.json')
            self.assertEqual(cfg['wine']['prefix'], str(self.new('data') / 'wineprefix'), die_after)
            self.assertEqual((self.new('data') / 'appdata' / gid / 'save.dat').read_bytes(),
                             b'appdata save', die_after)
        self.assertGreater(die_after, 10)

    def test_path_update_that_fails_is_retried(self):
        self.old_install()
        with patch.object(config, 'atomic', side_effect=OSError(28, 'No space left on device')):
            notes, warnings = migrate.run()
        self.assertIn('retried', warnings[0])
        self.assert_moved('data')
        self.assertIn('rpglaunch', self.json(self.new('config') / 'config.json')['wine']['prefix'])
        notes, warnings = migrate.run()
        self.assertEqual(warnings, [])
        self.assertIn('rpgrimoire', self.json(self.new('config') / 'config.json')['wine']['prefix'])

    def test_redirected_folders_are_left_alone(self):
        self.old_install()
        before = snapshot(self.tmp / 'xdg')
        config.use_dirs(*(self.tmp / 'xdg' / k / 'sandbox' for k in KINDS))
        self.assertEqual(migrate.run(), ([], []))
        self.assertEqual(snapshot(self.tmp / 'xdg'), before)


class LinkRegistryInsideGames(Base):
    """casefix registries written by rpglaunch live in the game folders."""

    def test_old_registry_is_extended_and_undone(self):
        from rpgrimoire import casefix
        game = fx.rmmv(self.games / 'mv')
        (game / 'www' / 'img' / 'pictures' / 'uppercase.png').symlink_to('UpperCase.PNG')
        self.put(game / '.rpgl' / 'links.rpgl-case', 'www/img/pictures/uppercase.png\n')
        self.put(game / 'www' / 'img' / 'pictures' / 'Second.PNG')
        self.assertGreater(casefix.apply(game, lambda _: None), 0)
        self.assertFalse((game / '.rpgrimoire').exists())
        self.assertGreater(casefix.undo(game), 1)
        self.assertEqual([p for p in game.rglob('*') if p.is_symlink()], [])

    def test_both_registries_are_undone_and_a_linked_old_one_is_refused(self):
        from rpgrimoire import casefix
        game = fx.rmmv(self.games / 'mv')
        pictures = game / 'www' / 'img' / 'pictures'
        (pictures / 'a').symlink_to('UpperCase.PNG')
        (pictures / 'b').symlink_to('UpperCase.PNG')
        self.put(game / '.rpgl' / 'links.rpgl-case', 'www/img/pictures/a\n')
        self.put(game / '.rpgrimoire' / 'links.rpgrimoire-case', 'www/img/pictures/b\n')
        self.assertEqual(casefix.undo(game), 2)
        target = self.put(self.tmp / 'victim', 'keep\n')
        (game / '.rpgl' / 'links.rpgl-case').symlink_to(target)
        with self.assertRaises(OSError):
            casefix.undo(game)
        self.assertEqual(casefix.apply(game, lambda _: None), 0)
        self.assertEqual(target.read_text(), 'keep\n')


if __name__ == '__main__':
    unittest.main()
