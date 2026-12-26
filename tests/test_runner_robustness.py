"""Runner selection, installation and supervision robustness.

Every test below failed on the code that preceded the matching fix; the
docstring of each class names the symptom that was reproduced. No real game,
runner or network host is used: runners are shell scripts and the only
server is a loopback socket.
"""
import tests  # noqa: F401  puts src/ on the path
import http.client
import http.server
import io
import json
import os
import socket
import subprocess
import sys
import tarfile
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from rpgrimoire import (cli, config, detect, easy_backend, launcher, library,
                       provision, runners, video)
from tests import fixtures as fx


class Sandbox(unittest.TestCase):
    """Redirect every RPGrimoire directory into a temporary folder."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        data, cache = self.tmp / 'data', self.tmp / 'cache'
        conf, state = self.tmp / 'conf', self.tmp / 'state'
        values = {
            'CONFIG_DIR': conf, 'DATA_DIR': data, 'STATE_DIR': state,
            'CACHE_DIR': cache, 'RUNNER_DIR': data / 'runners',
            'RTP_DIR': data / 'rtp', 'COVER_DIR': cache / 'covers',
            'WINEPREFIX': data / 'wineprefix',
            'CONFIG_FILE': conf / 'config.json',
            'LIBRARY_FILE': data / 'library.json',
            'LOG_FILE': state / 'rpgrimoire.log',
        }
        for name, value in values.items():
            patcher = patch.object(config, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        config.ensure_dirs()

    def script(self, name, body):
        path = self.tmp / name
        path.write_text('#!/bin/sh\n' + body)
        path.chmod(0o755)
        return path

    def cache_files(self):
        return [p.name for p in config.CACHE_DIR.iterdir() if p.name != 'covers']


def tarball(path, mode, payload=None):
    payload = payload if payload is not None else os.urandom(200_000)
    with tarfile.open(path, mode) as tf:
        info = tarfile.TarInfo('nwjs-v0.120.0-linux-x64/nw')
        info.size, info.mode = len(payload), 0o755
        tf.addfile(info, io.BytesIO(payload))
    return Path(path)


class ShortBody(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Length', '100000')
        self.end_headers()
        self.wfile.write(b'x' * 1000)
        self.wfile.flush()
        self.connection.shutdown(socket.SHUT_RDWR)

    def log_message(self, *args):
        pass


class InterruptedDownload(Sandbox):
    """A connection that closes early used to be reported as a success:
    http.client does not raise for a short body when read(amt) is used, so
    the truncated file became the cached archive."""

    def test_short_body_is_a_failure_and_leaves_nothing(self):
        server = http.server.HTTPServer(('127.0.0.1', 0), ShortBody)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        dest = config.CACHE_DIR / 'nwjs.tar.gz'
        ok = provision._download(f'http://127.0.0.1:{server.server_port}/a.tar.gz', dest)
        self.assertFalse(ok)
        self.assertEqual(self.cache_files(), [])

    def test_http_client_errors_do_not_escape(self):
        # IncompleteRead is an HTTPException, not an OSError.
        with patch.object(provision.urllib.request, 'urlopen',
                          side_effect=http.client.IncompleteRead(b'x', 10)):
            self.assertFalse(provision._download('https://example.invalid/a.tar.gz',
                                                 config.CACHE_DIR / 'a.tar.gz'))

    def test_failed_download_keeps_a_previous_good_archive(self):
        dest = config.CACHE_DIR / 'a.tar.gz'
        dest.write_bytes(b'previous')
        with patch.object(provision.urllib.request, 'urlopen',
                          side_effect=http.client.IncompleteRead(b'x', 10)):
            provision._download('https://example.invalid/a.tar.gz', dest)
        self.assertEqual(dest.read_bytes(), b'previous')


class TruncatedArchives(Sandbox):
    """A cached archive cut short raised EOFError, which nothing caught, so
    `doctor --net` crashed instead of downloading the runner again."""

    URL = 'https://dl.nwjs.io/v0.120.0/nwjs-v0.120.0-linux-x64.tar.gz'

    def test_safe_extract_reports_truncation_as_tar_error(self):
        for mode, ext in (('w:gz', 'gz'), ('w:xz', 'xz')):
            with self.subTest(ext):
                good = tarball(self.tmp / f'good.tar.{ext}', mode)
                cut = self.tmp / f'cut.tar.{ext}'
                data = good.read_bytes()
                cut.write_bytes(data[:len(data) // 2])
                with self.assertRaises(tarfile.TarError):
                    provision.safe_extract(cut, self.tmp / 'out')

    def test_truncated_cache_is_replaced_by_a_fresh_download(self):
        good = tarball(self.tmp / 'good.tar.gz', 'w:gz')
        data = good.read_bytes()
        (config.CACHE_DIR / Path(self.URL).name).write_bytes(data[:len(data) // 2])

        def download(url, dest):
            dest.write_bytes(data)
            return True

        with patch.object(provision, '_download', side_effect=download) as fetch:
            got = provision.fetch_nwjs({})
        self.assertIsNotNone(got)
        self.assertTrue(os.access(got, os.X_OK))
        self.assertEqual(fetch.call_count, 1)

    def test_truncated_download_is_not_kept_or_installed(self):
        data = tarball(self.tmp / 'good.tar.xz', 'w:xz').read_bytes()

        def download(url, dest):
            dest.write_bytes(data[:len(data) // 3])
            return True

        with patch.object(provision, '_download', side_effect=download):
            self.assertIsNone(provision.fetch_nwjs({}))
        self.assertEqual(self.cache_files(), [])


class ManagedPlayerIsNotARunner(Sandbox):
    """runners/easyrpg-video (and a half-installed .stage-* folder) was
    scanned like any other runner folder, so the managed video Player became
    the regular EasyRPG: used for every game, and without the integrity check
    that video.managed_player() applies."""

    def make(self, *parts):
        path = config.RUNNER_DIR.joinpath(*parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('#!/bin/sh\n')
        path.chmod(0o755)
        return path

    def test_managed_slot_is_not_found_by_the_generic_lookup(self):
        self.make(video.MANAGED_NAME, 'bin', 'easyrpg-player')
        with patch.object(provision.shutil, 'which', return_value=None):
            self.assertIsNone(provision.which('easyrpg', {}))

    def test_half_installed_stage_folder_is_ignored(self):
        self.make('.stage-abc123', 'easyrpg-player')
        with patch.object(provision.shutil, 'which', return_value=None):
            self.assertIsNone(provision.which('easyrpg', {}))

    def test_a_player_dropped_in_the_runner_folder_is_still_found(self):
        player = self.make('easyrpg-player')
        with patch.object(provision.shutil, 'which', return_value=None):
            self.assertEqual(provision.which('easyrpg', {}), player)

    def test_names_stay_in_sync(self):
        self.assertIn(video.MANAGED_NAME, provision.MANAGED_DIRS)


class FontConfigCache(Sandbox):
    """An empty or truncated fonts.conf (interrupted write, or a second game
    starting while the first one wrote it) was kept forever because only its
    existence was checked, and the MV runtime aborts on a broken fontconfig."""

    def conf(self):
        return config.DATA_DIR / 'nwjs-mv' / 'fonts.conf'

    def test_empty_file_is_rewritten(self):
        self.conf().parent.mkdir(parents=True)
        self.conf().write_text('')
        runners._mv_fontconfig()
        self.assertIn('<fontconfig>', self.conf().read_text(encoding='utf-8'))

    def test_truncated_file_is_rewritten(self):
        self.conf().parent.mkdir(parents=True)
        self.conf().write_text('<?xml version="1.0"?>\n<fontconfig>\n  <dir>/usr/sh')
        runners._mv_fontconfig()
        text = self.conf().read_text(encoding='utf-8')
        self.assertTrue(text.rstrip().endswith('</fontconfig>'))

    def test_cache_directory_follows_the_current_configuration(self):
        runners._mv_fontconfig()
        moved = self.tmp / 'other-cache'
        with patch.object(config, 'CACHE_DIR', moved):
            runners._mv_fontconfig()
        self.assertIn(str(moved / 'nwjs-mv-fonts'), self.conf().read_text(encoding='utf-8'))

    def test_valid_file_is_left_untouched(self):
        runners._mv_fontconfig()
        before = self.conf().stat().st_mtime_ns
        runners._mv_fontconfig()
        self.assertEqual(self.conf().stat().st_mtime_ns, before)


class WinePrefix(Sandbox):
    """An empty "prefix" resolved to the current directory, so Wine created
    its prefix wherever RPGrimoire had been started."""

    def plan(self, wine_cfg):
        game = self.tmp / 'g'
        game.mkdir(exist_ok=True)
        (game / 'RPG_RT.exe').write_bytes(b'x')
        cwd = os.getcwd()
        os.chdir(self.tmp)
        self.addCleanup(os.chdir, cwd)
        return runners.plan_wine(game, 'rm2k', {'wine': wine_cfg}, '/usr/bin/wine')

    def test_empty_prefix_uses_the_default(self):
        for raw in ('', '   '):
            with self.subTest(raw=raw):
                self.assertEqual(self.plan({'prefix': raw}).env['WINEPREFIX'],
                                 str(config.WINEPREFIX.resolve()))

    def test_explicit_prefix_is_kept(self):
        mine = self.tmp / 'my prefix'
        self.assertEqual(self.plan({'prefix': str(mine)}).env['WINEPREFIX'], str(mine.resolve()))


class EncodingSetting(Sandbox):
    """A code page typed with full-width digits (common with a Japanese IME)
    was passed on unchanged and "cp932" was dropped, so EasyRPG did not
    receive a usable --encoding."""

    def argv(self, value):
        game = self.tmp / 'g'
        game.mkdir(exist_ok=True)
        plan = runners.plan_easyrpg(game, {'easyrpg': {'encoding': value}}, Path('/bin/true'))
        return plan.argv

    def test_full_width_digits_become_ascii(self):
        self.assertEqual(self.argv('\uff19\uff13\uff12')[1:], ['--encoding', '932'])

    def test_cp_prefix_and_spaces_are_accepted(self):
        for raw in ('cp932', 'CP932', ' 932 ', 'windows-932'):
            with self.subTest(raw=raw):
                self.assertEqual(self.argv(raw)[1:], ['--encoding', '932'])

    def test_garbage_is_ignored(self):
        for raw in ('', 'auto', 'sjis', '9 3 2', '\u00b2'):
            with self.subTest(raw=raw):
                self.assertEqual(self.argv(raw), ['/bin/true'])

    def test_flatpak_gets_the_normalised_value_too(self):
        game = self.tmp / 'g'
        game.mkdir()
        player = easy_backend.Flatpak('/usr/bin/flatpak', '0.8')
        plan = runners.plan_easyrpg(game, {'easyrpg': {'encoding': '\uff19\uff13\uff12'}}, player)
        self.assertEqual(plan.argv[plan.argv.index('--encoding') + 1], '932')


class OverrideFileBom(Sandbox):
    """.rpgrimoireengine saved by a Windows editor starts with a BOM; the engine
    name was then unrecognised and the forced engine was silently ignored."""

    def test_bom_is_ignored(self):
        game = self.tmp / 'g'
        game.mkdir()
        (game / '.rpgrimoireengine').write_bytes(b'\xef\xbb\xbfmz\r\n')
        self.assertEqual(detect.detect(game).engine, detect.RMMZ)

    def test_plain_file_still_works(self):
        game = self.tmp / 'g'
        game.mkdir()
        (game / '.rpgrimoireengine').write_text('2003\n')
        self.assertEqual(detect.detect(game).engine, detect.RM2K3)


class ShiftJisMovieNames(Sandbox):
    """Movie files whose on-disk names are raw Shift-JIS bytes (an archive
    unpacked without an encoding) were not found when a character ends in
    0x5C: the name was cut at that byte as if it were a folder separator."""

    NAME = '\u30bd\u30f3\u30b0.avi'          # 0x83 0x5C ... in CP932

    def setUp(self):
        super().setUp()
        self.game = self.tmp / 'game'
        (self.game / 'Movie').mkdir(parents=True)
        self.raw = self.NAME.encode('cp932')
        self.path = os.fsdecode(os.fsencode(self.game / 'Movie') + b'/' + self.raw)
        Path(self.path).write_bytes(b'0' * 20000)

    def test_raw_byte_file_is_found_by_cp932_name(self):
        index = video.MovieIndex(self.game)
        self.assertEqual(index.resolve(self.raw, '932'), Path(self.path))
        self.assertEqual(index.resolve(self.raw[:-4], '932'), Path(self.path))

    def test_found_without_an_encoding_setting(self):
        index = video.MovieIndex(self.game)
        self.assertEqual(index.resolve(self.raw), Path(self.path))

    def test_the_line_printed_by_the_player_reaches_the_file(self):
        line = (b"Warning: Couldn't play movie: " + self.raw +
                b'. Movie playback is not implemented (yet).\n')
        played = []

        def fake_play(player, movie, cfg, popen=None):
            played.append(movie)
            return video.PlayResult(True, 0, 0.1)

        cfg = {'easyrpg': {'encoding': '932'}, 'video': {'refocus': False, 'pause_game': 'none'}}
        bridge = video.Bridge(self.game, cfg, video.ExtPlayer('mpv', '/bin/true'), lambda m: None)
        with patch.object(video, 'play_file', side_effect=fake_play):
            bridge.on_line(line)
        self.assertEqual(played, [Path(self.path)])

    def test_utf8_names_still_work(self):
        (self.game / 'Movie' / 'caf\u00e9.avi').write_bytes(b'0' * 20000)
        index = video.MovieIndex(self.game)
        self.assertEqual(index.resolve('caf\u00e9'.encode('utf-8')).name, 'caf\u00e9.avi')
        self.assertEqual(index.resolve(b'CAF\xc3\x89').name, 'caf\u00e9.avi')


class ConcurrentRuns(Sandbox):
    """Two `rpgrimoire run` processes each saved the index they loaded at start,
    so whichever ended last erased the other game's play count and time."""

    def entry(self, name):
        folder = self.tmp / name
        fx.rm2k(folder)
        return library.Game(gid=library.make_gid(folder), path=str(folder.resolve()),
                            name=name, engine='rm2k')

    def test_second_game_does_not_erase_the_first_ones_record(self):
        one, two = self.entry('One'), self.entry('Two')
        library.save_index([one, two])

        def fake_run(game, cfg, wait):
            if game.name == 'Two':
                # Another `rpgrimoire run` finishes meanwhile and records game One.
                other = {g.name: g for g in library.load_index()}
                other['One'].play_count, other['One'].last_played = 1, 111.0
                library.save_index(list(other.values()))
            game.play_count += 1
            return 0

        args = SimpleNamespace(target=two.path, runner=None, dry_run=False)
        with patch.object(cli.launcher, 'run', side_effect=fake_run):
            self.assertEqual(cli.cmd_run(args, {'movies': {'min_bytes': 16384}}), 0)
        saved = {g.name: g for g in library.load_index()}
        self.assertEqual(saved['One'].play_count, 1)
        self.assertEqual(saved['One'].last_played, 111.0)
        self.assertEqual(saved['Two'].play_count, 1)

    def test_changes_made_elsewhere_to_the_same_game_survive(self):
        one = self.entry('One')
        library.save_index([one])

        def fake_run(game, cfg, wait):
            other = library.load_index()
            other[0].alias, other[0].favorite = 'Renamed', True
            library.save_index(other)
            game.play_count += 1
            return 0

        args = SimpleNamespace(target=one.path, runner=None, dry_run=False)
        with patch.object(cli.launcher, 'run', side_effect=fake_run):
            cli.cmd_run(args, {'movies': {'min_bytes': 16384}})
        (saved,) = library.load_index()
        self.assertEqual((saved.alias, saved.favorite, saved.play_count), ('Renamed', True, 1))


class LogFailureMustNotKillTheGame(Sandbox):
    """When the log could not be written (disk full) monitor() raised and the
    launcher closed the pipe, so the game died of SIGPIPE on its next print."""

    class FullDisk:
        class buffer:
            @staticmethod
            def write(data):
                raise OSError(28, 'No space left on device')

        def write(self, text):
            raise OSError(28, 'No space left on device')

        def flush(self):
            pass

    def test_game_keeps_running_and_is_fully_drained(self):
        code = ('for i in range(4000):\n'
                '    print("line", i, "x" * 60)\nprint("end")\n')
        proc = subprocess.Popen([sys.executable, '-c', code], stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT)
        self.addCleanup(proc.kill)
        easy_backend.monitor(proc, self.FullDisk(), 'gid', lambda m: None, warn=True)
        self.assertEqual(proc.wait(timeout=20), 0)

    def test_output_hook_still_sees_every_line_after_a_write_failure(self):
        code = 'print("a")\nprint("b")\nprint("c")\n'
        proc = subprocess.Popen([sys.executable, '-c', code], stdout=subprocess.PIPE)
        self.addCleanup(proc.kill)
        seen = []
        easy_backend.monitor(proc, self.FullDisk(), 'gid', lambda m: None, warn=False,
                             hook=seen.append)
        self.assertEqual([s.strip() for s in seen], [b'a', b'b', b'c'])
        proc.wait(timeout=20)


    def test_unexpected_monitor_error_does_not_close_the_pipe_on_the_game(self):
        code = 'for i in range(4000):\n    print("line", i, "x" * 60)\n'
        proc = subprocess.Popen([sys.executable, '-c', code], stdout=subprocess.PIPE)
        self.addCleanup(proc.kill)
        with patch.object(easy_backend, 'WARNING') as warning:
            warning.search.side_effect = RuntimeError('unexpected failure in the monitor')
            easy_backend.monitor(proc, self.FullDisk(), 'gid', lambda m: None, warn=True)
        self.assertEqual(proc.wait(timeout=20), 0)


class MkxpNonUtf8Path(Sandbox):
    """gameFolder with a Shift-JIS path was written as a lone-surrogate JSON
    escape that mkxp-z cannot decode. It is now written as an ASCII symbolic
    link to the folder (mkxp-z only changes into the game when gameFolder is
    set; see tests/test_robustness_round.py)."""

    def test_non_utf8_game_folder_is_not_written_as_surrogates(self):
        raw = os.fsencode(self.tmp) + b'/\x82\xa0\x82\xa2 Game'
        os.mkdir(raw)
        exe_dir = self.tmp / 'mkxp'
        exe_dir.mkdir()
        target = runners.write_mkxp_json(exe_dir / 'mkxp-z', os.fsdecode(raw), detect.RMVXACE,
                                         config.validate({}))
        text = target.read_text(encoding='utf-8')
        self.assertNotIn('\\udc', text)
        # Changed from `assertNotIn('gameFolder', ...)`: leaving it out makes
        # mkxp-z use the folder of its own executable, not the game's.
        folder = json.loads(text)['gameFolder']
        self.assertTrue(folder.isascii())
        self.assertEqual(os.path.realpath(os.fsencode(folder)), os.path.realpath(raw))

    def test_utf8_game_folder_is_still_written(self):
        game = self.tmp / 'Jogo A\u00e7\u00e3o com espa\u00e7os'
        game.mkdir()
        exe_dir = self.tmp / 'mkxp'
        exe_dir.mkdir()
        target = runners.write_mkxp_json(exe_dir / 'mkxp-z', game, detect.RMXP, config.validate({}))
        self.assertEqual(json.loads(target.read_text(encoding='utf-8'))['gameFolder'], str(game))


class NwOverlayCleanup(Sandbox):
    """Each launch with the speed tool created a rpgrimoire-speed-* folder in the
    cache and never removed it."""

    def test_overlay_is_removed_after_the_game_exits(self):
        record = self.tmp / 'record.txt'
        fake = self.script('nw', 'for last; do :; done\n'
                                 'test -f "$last/rpgrimoire-speed.js" && echo overlay >> "$RECORD"\n'
                                 'exit 0\n')
        game = self.tmp / 'games' / 'MZ Game'
        fx.rmmz(game)
        (game / 'save').mkdir()
        cfg = config.validate({'runner_paths': {'nwjs': str(fake)},
                               'cheats': {'enable_cheats': True},
                               'casefix': {'nwjs': False}})
        entry = library.Game(gid=library.make_gid(game), path=str(game.resolve()),
                             name='MZ Game', engine=detect.RMMZ)
        with patch.dict(os.environ, {'RECORD': str(record)}):
            code = launcher.run(entry, cfg)
        self.assertEqual(code, 0)
        self.assertEqual(record.read_text().split(), ['overlay'], 'the game never saw the overlay')
        self.assertEqual(list(config.CACHE_DIR.glob('rpgrimoire-speed-*')), [])
        self.assertTrue((game / 'index.html').is_file())


@unittest.skipIf(os.geteuid() == 0, 'root ignores directory permissions')
class ReadOnlyMkxpFolder(Sandbox):
    """mkxp-z installed in a folder RPGrimoire cannot write failed at launch
    ("Permission denied") instead of falling back to the next runner."""

    def test_falls_back_to_wine_and_says_why(self):
        record = self.tmp / 'record.txt'
        ro = self.tmp / 'opt-mkxp'
        ro.mkdir()
        mkxp = ro / 'mkxp-z'
        mkxp.write_text('#!/bin/sh\necho mkxp >> "$RECORD"\n')
        mkxp.chmod(0o755)
        ro.chmod(0o555)
        self.addCleanup(ro.chmod, 0o755)
        wine = self.script('wine', 'echo wine >> "$RECORD"\n')
        game = self.tmp / 'games' / 'Ace'
        fx.rmvxace(game)
        cfg = config.validate({'runner_paths': {'mkxpz': str(mkxp), 'wine': str(wine)}})
        entry = library.Game(gid=library.make_gid(game), path=str(game.resolve()),
                             name='Ace', engine=detect.RMVXACE)
        with patch.dict(os.environ, {'RECORD': str(record)}):
            code = launcher.run(entry, cfg)
        self.assertEqual(record.read_text().split(), ['wine'])
        self.assertEqual(code, 0)
        self.assertIn('is not writable', config.LOG_FILE.read_text(encoding='utf-8'))


class RejectedConfig(Sandbox):
    """A config.json that failed validation was replaced by the defaults the
    next time anything saved the settings (for example adding a folder in the
    library), destroying the user's file."""

    def test_rejected_file_is_preserved_before_it_can_be_overwritten(self):
        original = json.dumps({'library_paths': ['/games/rpg'], 'video': {'volume': 500},
                               'runner_paths': {'nwjs': '/opt/nw/nw'}}).encode()
        config.CONFIG_FILE.write_bytes(original)
        config.CONFIG_FILE.with_suffix('.pre-noctis.json').write_bytes(b'{}')
        with patch.object(config, 'PROBLEMS', []), self.assertWarns(UserWarning):
            cfg = config.load()
        cfg['library_paths'].append('/games/new')
        config.save(cfg)
        kept = [p for p in config.CONFIG_DIR.iterdir() if p.read_bytes() == original]
        self.assertEqual(len(kept), 1, 'the user file was lost')

    def test_loading_twice_keeps_a_single_copy(self):
        config.CONFIG_FILE.write_text('{"video": {"volume": 500}}')
        for _ in range(2):
            with patch.object(config, 'PROBLEMS', []), self.assertWarns(UserWarning):
                config.load()
        self.assertEqual(len(list(config.CONFIG_DIR.glob('config.rejected-*.json'))), 1)

    def test_valid_file_is_not_copied(self):
        config.save(config.load())
        config.load()
        self.assertEqual(list(config.CONFIG_DIR.glob('config.rejected-*.json')), [])


if __name__ == '__main__':
    unittest.main()
