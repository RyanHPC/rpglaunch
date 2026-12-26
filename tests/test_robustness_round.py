"""Messages and robustness round: persistence, cutscene freeze, key file, runner
choice, NW.js versions, mkxp-z non-UTF-8 folders, configuration and CLI."""
import tests  # noqa: F401  puts src/ on the path
import codecs
import io
import json
import os
import signal
import subprocess
import sys
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from rpgrimoire import cli, config, detect, launcher, library, provision, runners, video
from tests.test_runner_robustness import Sandbox

ROOT = Path(__file__).resolve().parent.parent


def game(gid='aaaaaaaaaaaa', **kw):
    return library.Game(gid, kw.pop('path', '/tmp/x-' + gid), kw.pop('name', 'Game ' + gid),
                        kw.pop('engine', 'rmxp'), **kw)


class GuiPersistence(Sandbox):
    """The window saved the whole list it held and erased what `rpgrimoire run`
    recorded while it was open."""

    def test_plays_recorded_meanwhile_survive_a_gui_save(self):
        library.save_index([game()])
        mine = library.load_index()
        base = library.snapshot(mine)          # the window opens here
        played = game(last_played=1000.0, play_count=3, runner='easyrpg', last_exit_code=0)
        library.record_run(played)             # `rpgrimoire run` finishes meanwhile
        mine[0].favorite = True                # the user stars the game in the window
        library.persist(mine, base)
        saved = library.load_index()[0]
        self.assertTrue(saved.favorite)
        self.assertEqual((saved.play_count, saved.last_played, saved.runner), (3, 1000.0, 'easyrpg'))
        self.assertEqual(mine[0].play_count, 3, 'the window must see the new count too')

    def test_old_save_index_erased_the_record(self):
        library.save_index([game()])
        mine = library.load_index()
        library.record_run(game(play_count=3))
        mine[0].favorite = True
        library.save_index(mine)               # what the window used to do
        self.assertEqual(library.load_index()[0].play_count, 0)

    def test_games_added_elsewhere_are_kept_and_removed_ones_stay_removed(self):
        library.save_index([game('aaaaaaaaaaaa'), game('bbbbbbbbbbbb')])
        mine = library.load_index()
        base = library.snapshot(mine)
        library.record_run(game('cccccccccccc', play_count=1))   # a folder run by path
        mine[:] = [g for g in mine if g.gid != 'bbbbbbbbbbbb']   # removed in the window
        library.persist(mine, base)
        self.assertEqual(sorted(g.gid for g in library.load_index()),
                         ['aaaaaaaaaaaa', 'cccccccccccc'])

    def test_a_field_changed_here_wins_and_untouched_ones_follow_the_file(self):
        library.save_index([game()])
        mine = library.load_index()
        base = library.snapshot(mine)
        other = library.load_index()
        other[0].runner_override = 'wine'      # `rpgrimoire set-runner` meanwhile
        library.save_index(other)
        mine[0].alias = 'Renamed'
        library.persist(mine, base)
        saved = library.load_index()[0]
        self.assertEqual((saved.alias, saved.runner_override), ('Renamed', 'wine'))

    @unittest.skipUnless(os.getenv('QT_QPA_PLATFORM') == 'offscreen', 'offscreen only')
    def test_window_persist_merges(self):
        try:
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest('PySide6 unavailable')
        from rpgrimoire.gui_qt import Window
        app = QApplication.instance() or QApplication([])
        library.save_index([game()])
        w = Window(config.validate({}))
        library.record_run(game(play_count=5))
        w.games[0].favorite = True
        w.persist()
        saved = library.load_index()[0]
        self.assertEqual((saved.favorite, saved.play_count), (True, 5))
        w.close()
        app.processEvents()


@unittest.skipUnless(os.path.isdir('/proc/self'), 'needs /proc')
class FrozenGameSurvivesLauncherDeath(unittest.TestCase):
    """SIGKILL of the launcher during a cutscene left the game in SIGSTOP."""

    @staticmethod
    def state(pid):
        with open(f'/proc/{pid}/stat') as fh:
            return fh.read().rpartition(')')[2].split()[0]

    def test_sigkill_of_the_launcher_resumes_the_game(self):
        victim = subprocess.Popen(['sleep', '60'])
        self.addCleanup(victim.wait)
        self.addCleanup(victim.kill)
        code = f'''
import os, signal, sys
sys.path.insert(0, {str(ROOT / 'src')!r})
from rpgrimoire import video
class P:
    pid = {victim.pid}
    def poll(self): return None
b = video.Bridge("/tmp", {{}}, None, lambda m: None)
b.attach(P())
b._freeze()
print("frozen", flush=True)
os.kill(os.getpid(), signal.SIGKILL)
'''
        run = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True)
        self.assertEqual(run.returncode, -signal.SIGKILL, run.stderr)
        self.assertIn('frozen', run.stdout)
        for _ in range(100):
            if self.state(victim.pid) != 'T':
                break
            time.sleep(0.1)
        self.assertNotEqual(self.state(victim.pid), 'T', 'the game stayed frozen')

    def test_normal_thaw_releases_the_guard_without_signalling(self):
        victim = subprocess.Popen(['sleep', '60'])
        self.addCleanup(victim.wait)
        self.addCleanup(victim.kill)
        guard = video.ThawGuard([victim.pid])
        proc = guard.proc
        os.kill(victim.pid, signal.SIGSTOP)    # stopped by someone else, later
        time.sleep(0.2)
        guard.release()
        self.assertEqual(proc.returncode, 0)
        time.sleep(0.2)
        self.assertEqual(self.state(victim.pid), 'T', 'a released guard must not continue anything')
        os.kill(victim.pid, signal.SIGCONT)

    def test_bridge_thaws_and_releases_the_guard(self):
        sent, made = [], []

        class P:
            pid = 4242
            def poll(self): return None

        class G:
            released = False
            def release(self): self.released = True

        def make(pids):
            made.append(G())
            return made[-1]

        b = video.Bridge('/tmp', {}, None, lambda m: None, kill=lambda p, s: sent.append((p, s)),
                         tree=lambda pid: [pid], make_guard=make)
        b.attach(P())
        b._freeze()
        self.assertEqual(sent, [(4242, signal.SIGSTOP)])
        self.assertTrue(made)
        b._thaw()
        self.assertTrue(made[0].released)
        self.assertEqual(sent[-1], (4242, signal.SIGCONT))


class InputConfAtomic(Sandbox):
    """The mpv key file was truncated in place, so a player started halfway
    through a rewrite (or a crash in the middle) saw a partial file."""

    def test_rewrite_replaces_the_file_instead_of_editing_it(self):
        conf = video._input_conf(True)
        conf.write_text('stale\n')
        with conf.open() as reader:            # a running mpv has it open
            video._input_conf(True)
            self.assertEqual(reader.read(), 'stale\n', 'the open file was modified in place')
        self.assertIn('ESC quit', conf.read_text())
        self.assertEqual([p.name for p in conf.parent.iterdir() if p.name.endswith('.conf')],
                         ['input-skip.conf'])

    def test_undecodable_file_is_rewritten_not_a_traceback(self):
        conf = video._input_conf(True)
        conf.write_bytes(b'\xff\xfe\x00')
        self.assertEqual(video._input_conf(True), conf)
        self.assertIn('q quit', conf.read_text())

    def test_unwritable_cache_is_reported_in_the_result(self):
        with patch.object(video, '_input_conf', side_effect=PermissionError(13, 'Permission denied')):
            result = video.play_file(video.ExtPlayer('mpv', '/bin/true'), Path('/tmp/a.avi'), {})
        self.assertFalse(result.played)
        self.assertIn('key file', result.reason)


class RequestedRunnerIsExplained(unittest.TestCase):
    ALL = {runners.EASYRPG: '/e', runners.MKXPZ: '/m', runners.NWJS: '/n',
           runners.NWJS_MV: '/v', runners.WINE: '/w'}

    def test_missing_requested_runner_says_why(self):
        avail = {**self.ALL, runners.WINE: None}
        runner, why = runners.choose(detect.RM2K, False, 'wine', avail)
        self.assertEqual(runner, runners.EASYRPG)
        self.assertIn("'wine'", why)
        self.assertIn('not installed', why)
        self.assertIn('automatic choice', why)

    def test_unknown_runner_name_is_reported(self):
        runner, why = runners.choose(detect.RMXP, False, 'mkxp-z', self.ALL)
        self.assertEqual(runner, runners.MKXPZ)
        self.assertIn('not a runner name', why)

    def test_usable_request_is_unchanged(self):
        self.assertEqual(runners.choose(detect.RMMV, False, 'wine', self.ALL),
                         ('wine', 'forced by user: wine'))

    def test_cli_warns_before_running(self):
        g = game(engine=detect.RM2K, path='/tmp')
        out, err = io.StringIO(), io.StringIO()
        avail = {**self.ALL, runners.WINE: None}
        with patch.object(library, 'load_index', return_value=[g]), \
                patch.object(launcher, 'available_runners', return_value=avail), \
                patch.object(launcher, 'prepare') as prep, \
                redirect_stdout(out), redirect_stderr(err):
            prep.return_value = runners.Plan('easyrpg', [], {}, '/tmp', 'x')
            cli.cmd_run(type('A', (), dict(target=g.gid, runner='wine', dry_run=True,
                                           cmd='run', fix_asset_names=False))(), config.validate({}))
        self.assertIn("'wine'", err.getvalue())


class NwjsVersionChoice(Sandbox):
    def install(self, kind, version):
        folder = config.RUNNER_DIR / kind / f'nwjs-v{version}-linux-x64'
        folder.mkdir(parents=True)
        exe = folder / 'nw'
        exe.write_text('#!/bin/sh\n')
        exe.chmod(0o755)
        return exe

    def test_configured_release_wins_with_two_installed(self):
        old, new = self.install('nwjs', '0.119.0'), self.install('nwjs', '0.120.0')
        with patch.object(provision, 'BUNDLED', {}):
            self.assertEqual(provision.which('nwjs', {'nwjs_version': '0.120.0'}), new)
            self.assertEqual(provision.which('nwjs', {'nwjs_version': '0.119.0'}), old)

    def test_mv_slot_uses_its_own_key(self):
        a, b = self.install('nwjs-mv', '0.29.4'), self.install('nwjs-mv', '0.30.0')
        with patch.object(provision, 'BUNDLED', {}):
            self.assertEqual(provision.which('nwjs_mv', {'nwjs_mv_version': '0.30.0'}), b)
            self.assertEqual(provision.which('nwjs_mv', {}), a)

    def test_mismatch_is_explained(self):
        old = self.install('nwjs', '0.119.0')
        note = provision.version_note('nwjs', old, {'nwjs_version': '0.120.0'})
        self.assertIn('0.119.0', note)
        self.assertIn('doctor --net', note)
        self.assertEqual(provision.version_note('nwjs', old, {'nwjs_version': '0.119.0'}), '')

    def test_extraction_prefers_the_release_just_downloaded(self):
        self.install('nwjs', '0.119.0')
        new = self.install('nwjs', '0.120.0')
        archive = self.tmp / 'x.tar.gz'
        import tarfile
        with tarfile.open(archive, 'w:gz') as tf:
            tf.add(new.parent, arcname='nwjs-v0.120.0-linux-x64')
        got = provision._extract(archive, config.RUNNER_DIR / 'nwjs', ('nw',), '0.120.0')
        self.assertEqual(got.parent.name, 'nwjs-v0.120.0-linux-x64')

    def test_bad_version_is_rejected_by_the_config(self):
        with self.assertRaisesRegex(ValueError, 'nwjs_version'):
            config.validate({'nwjs_version': '../../x'})


class MkxpShiftJisFolder(Sandbox):
    """mkxp-z only changes into the game when "gameFolder" is set; otherwise
    it stays in the folder of its executable (src/main.cpp, src/config.cpp)."""

    def test_game_folder_resolves_to_the_real_folder(self):
        raw = os.fsencode(self.tmp) + b'/\x83\x65\x83\x58\x83\x67'
        os.mkdir(raw)
        open(raw + b'/Game.ini', 'w').close()
        exe_dir = self.tmp / 'mkxp'
        exe_dir.mkdir()
        target = runners.write_mkxp_json(exe_dir / 'mkxp-z', os.fsdecode(raw), detect.RMXP,
                                         config.validate({}))
        folder = json.loads(target.read_text(encoding='utf-8'))['gameFolder']
        self.assertTrue(folder.isascii())
        old = os.getcwd()
        try:
            os.chdir(folder)                   # what mkxp-z does with gameFolder
            self.assertEqual(os.fsencode(os.getcwd()), os.path.realpath(raw))
            self.assertTrue(os.path.exists('Game.ini'))
        finally:
            os.chdir(old)

    def test_link_is_stable_and_never_inside_the_game(self):
        raw = os.fsencode(self.tmp) + b'/\x83\x65 game'
        os.mkdir(raw)
        exe_dir = self.tmp / 'mkxp'
        exe_dir.mkdir()
        first = runners.write_mkxp_json(exe_dir / 'mkxp-z', os.fsdecode(raw), detect.RMXP, config.validate({}))
        one = json.loads(first.read_text())['gameFolder']
        runners.write_mkxp_json(exe_dir / 'mkxp-z', os.fsdecode(raw), detect.RMXP, config.validate({}))
        self.assertEqual(one, json.loads(first.read_text())['gameFolder'])
        self.assertEqual(os.listdir(raw), [])


class ConfigMessages(Sandbox):
    def test_messages_name_the_setting_and_the_rule(self):
        cases = [({'ui': {'theme': 'neon'}}, 'ui.theme'), ({'video': {'volume': 500}}, 'video.volume'),
                 ({'scan_max_depth': '4'}, 'scan_max_depth'), ({'library_paths': 'x'}, 'library_paths'),
                 ({'profiles': {'abc': {'args': "'x"}}}, 'profiles.abc')]
        for user, expect in cases:
            with self.assertRaises(ValueError) as cm:
                config.validate(user)
            self.assertIn(expect, str(cm.exception))
        with self.assertRaisesRegex(ValueError, 'allowed range 0 to 100'):
            config.validate({'video': {'volume': 500}})

    def test_load_explains_what_happened_and_where_the_copy_is(self):
        config.CONFIG_FILE.write_text('{"video": {"volume": 500}}')
        with patch.object(config, 'PROBLEMS', []) as problems, self.assertWarns(UserWarning):
            config.load()
        self.assertIn('video.volume', problems[0])
        self.assertIn('NOT used', problems[0])
        self.assertIn('config.rejected-', problems[0])

    def test_unknown_key_is_reported_with_a_suggestion(self):
        config.CONFIG_FILE.write_text('{"scann_max_depth": 3, "video": {"volum": 3}}')
        with patch.object(config, 'PROBLEMS', []) as problems, self.assertWarns(UserWarning):
            cfg = config.load()
        self.assertEqual(cfg['scan_max_depth'], 4)
        self.assertTrue(any("did you mean 'scan_max_depth'" in p for p in problems))
        self.assertTrue(any("'video.volume'" in p for p in problems))

    def test_known_free_form_sections_do_not_warn(self):
        config.CONFIG_FILE.write_text(json.dumps({'mkxp': {'linker': 'off', 'functions': {}},
                                                  'nwjs_mv': {'force_egl': False}}))
        with patch.object(config, 'PROBLEMS', []) as problems:
            config.load()
        self.assertEqual(problems, [])

    def test_unwritable_config_folder_does_not_abort_loading(self):
        with patch.object(config, 'ensure_dirs', side_effect=PermissionError(13, 'Permission denied')), \
                patch.object(config, 'PROBLEMS', []) as problems, self.assertWarns(UserWarning):
            cfg = config.load()
        self.assertEqual(cfg, config.DEFAULTS)
        self.assertIn('Permission denied', problems[0])

    def test_failed_save_names_the_file_and_keeps_the_old_one(self):
        config.save(config.load())
        before = config.CONFIG_FILE.read_bytes()
        with patch('os.replace', side_effect=OSError(28, 'No space left on device')):
            with self.assertRaises(OSError) as cm:
                config.save({**config.DEFAULTS, 'scan_max_depth': 9})
        self.assertIn(str(config.CONFIG_FILE), str(cm.exception))
        self.assertEqual(config.CONFIG_FILE.read_bytes(), before)
        self.assertEqual([p.name for p in config.CONFIG_DIR.iterdir() if '.tmp' in p.name or p.name.startswith('tmp')], [])


class DamagedIndex(Sandbox):
    def test_corrupt_index_is_copied_before_a_scan_overwrites_it(self):
        raw = b'{"games": [ not json'
        config.LIBRARY_FILE.write_bytes(raw)
        with patch.object(config, 'PROBLEMS', []) as problems, self.assertWarns(UserWarning):
            self.assertEqual(library.load_index(), [])
        library.save_index([game()])           # what the next scan does
        copies = list(config.LIBRARY_FILE.parent.glob('library.damaged-*.json'))
        self.assertEqual(len(copies), 1)
        self.assertEqual(copies[0].read_bytes(), raw)
        self.assertIn('kept as library.damaged-', problems[0])

    def test_partly_valid_index_keeps_the_good_rows_and_a_copy(self):
        good = game().to_dict()
        config.LIBRARY_FILE.write_text(json.dumps({'games': [good, None, {'gid': 'x'}]}))
        with patch.object(config, 'PROBLEMS', []) as problems, self.assertWarns(UserWarning):
            self.assertEqual(len(library.load_index()), 1)
        self.assertEqual(len(problems), 2)
        self.assertIn('not a JSON object', problems[0])
        self.assertIn('missing path, name, engine', problems[1])
        self.assertEqual(len(list(config.LIBRARY_FILE.parent.glob('library.damaged-*.json'))), 1)


class LogHandling(Sandbox):
    def test_log_is_rotated_when_it_grows_too_large(self):
        config.LOG_FILE.write_bytes(b'x' * 100)
        launcher._rotate_log(config.LOG_FILE, limit=50)
        self.assertFalse(config.LOG_FILE.exists())
        self.assertEqual(config.LOG_FILE.with_name('rpgrimoire.log.1').read_bytes(), b'x' * 100)

    def test_unwritable_log_does_not_stop_the_launch(self):
        with patch.object(config, 'LOG_FILE', self.tmp / 'no-such-dir' / 'x.log'), \
                patch.object(config, 'ensure_dirs'), redirect_stderr(io.StringIO()) as err:
            log, fh = launcher._logger()
            log('hello')
            fh.close()
        self.assertIn('cannot write the log', err.getvalue())


class CliRobustness(Sandbox):
    def run_cli(self, *argv, env=None):
        full = {**os.environ, 'XDG_CONFIG_HOME': str(self.tmp / 'c'), 'XDG_DATA_HOME': str(self.tmp / 'd'),
                'XDG_STATE_HOME': str(self.tmp / 's'), 'XDG_CACHE_HOME': str(self.tmp / 'k'),
                'PYTHONPATH': str(ROOT / 'src'), **(env or {})}
        return subprocess.run([sys.executable, '-m', 'rpgrimoire', *argv], capture_output=True,
                              text=True, env=full, timeout=60, cwd=str(self.tmp))

    def test_casefix_and_movies_on_a_missing_folder_do_not_traceback(self):
        for cmd in ('casefix', 'movies'):
            run = self.run_cli(cmd, str(self.tmp / 'nope'))
            self.assertEqual(run.returncode, 2, run.stderr)
            self.assertNotIn('Traceback', run.stderr)
            self.assertIn('is not a folder', run.stderr)

    def test_closed_pipe_is_silent(self):
        data = self.tmp / 'd' / 'rpgrimoire'
        data.mkdir(parents=True)
        (data / 'library.json').write_text(json.dumps({'games': [
            game(f'{i:012x}', name=f'Game {i}').to_dict() for i in range(3000)]}))
        env = {**os.environ, 'XDG_CONFIG_HOME': str(self.tmp / 'c'), 'XDG_DATA_HOME': str(self.tmp / 'd'),
               'XDG_STATE_HOME': str(self.tmp / 's'), 'XDG_CACHE_HOME': str(self.tmp / 'k'),
               'PYTHONPATH': str(ROOT / 'src')}
        proc = subprocess.Popen([sys.executable, '-m', 'rpgrimoire', 'list'], env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        proc.stdout.readline()
        proc.stdout.close()
        err = proc.stderr.read().decode()
        proc.stderr.close()
        self.assertEqual(proc.wait(timeout=30), 141)
        self.assertNotIn('Traceback', err)
        self.assertNotIn('BrokenPipe', err)

    def test_unreadable_home_gives_a_message_not_a_traceback(self):
        blocked = self.tmp / 'ro'
        blocked.mkdir()
        blocked.chmod(0o555)
        self.addCleanup(blocked.chmod, 0o755)
        if os.access(blocked, os.W_OK):
            self.skipTest('running as a user that ignores permissions')
        run = self.run_cli('scan', env={'XDG_CONFIG_HOME': str(blocked / 'c'),
                                        'XDG_DATA_HOME': str(blocked / 'd'),
                                        'XDG_STATE_HOME': str(blocked / 's'),
                                        'XDG_CACHE_HOME': str(blocked / 'k')})
        self.assertEqual(run.returncode, 1)
        self.assertNotIn('Traceback', run.stderr)
        self.assertIn('cannot create the folder', run.stderr)

    def test_missing_game_folder_is_explained(self):
        g = game(path=str(self.tmp / 'gone'))
        err = io.StringIO()
        with patch.object(library, 'load_index', return_value=[g]), redirect_stderr(err):
            code = cli.cmd_run(type('A', (), dict(target=g.gid, runner=None, dry_run=True,
                                                  cmd='run', fix_asset_names=False))(), config.validate({}))
        self.assertEqual(code, 1)
        self.assertIn('not found', err.getvalue())
        self.assertIn('disk is not mounted', err.getvalue())

    def test_unencodable_characters_print_instead_of_raising(self):
        handler = codecs.lookup_error('rpgrimoire')
        raw = io.BytesIO()
        out = io.TextIOWrapper(raw, encoding='ascii', errors='rpgrimoire')
        out.write('A\u00e7\u00e3o \u30c6 \udc83e')
        out.flush()
        self.assertEqual(raw.getvalue(), b'A\\xe7\\xe3o \\u30c6 \x83e')
        self.assertTrue(callable(handler))

    def test_unexpected_error_is_one_message_and_exit_1(self):
        err = io.StringIO()
        with patch.object(cli, '_main', side_effect=KeyError('boom')), redirect_stderr(err):
            self.assertEqual(cli.main([]), 1)
        self.assertIn('unexpected error', err.getvalue())
        self.assertNotIn('Traceback', err.getvalue())

    def test_ctrl_c_exits_130(self):
        with patch.object(cli, '_main', side_effect=KeyboardInterrupt), redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main([]), 130)


if __name__ == '__main__':
    unittest.main()
