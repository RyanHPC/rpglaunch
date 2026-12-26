"""Audit round: hostile game folders, per-key config recovery, concurrent
saves, linked game folders, unknown library fields and the speed tool."""
import tests  # noqa: F401  puts src/ on the path
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import time
import tracemalloc
import unittest
import warnings
import zipfile
import zlib
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from rpgrimoire import casefix, cli, config, covers, library
from tests import fixtures
from tests.test_runner_robustness import Sandbox

ROOT = Path(__file__).resolve().parent.parent
NOT_ROOT = unittest.skipIf(os.geteuid() == 0, 'root ignores file permissions')


class Quiet(Sandbox):
    """Sandbox that collects configuration warnings instead of printing them."""

    def setUp(self):
        super().setUp()
        config.ensure_dirs()
        self.problems = []
        patcher = patch.object(config, 'PROBLEMS', self.problems)
        patcher.start()
        self.addCleanup(patcher.stop)
        catcher = warnings.catch_warnings()
        catcher.__enter__()
        self.addCleanup(catcher.__exit__, None, None, None)
        warnings.simplefilter('ignore', UserWarning)
        self.tmp = Path(config.CONFIG_DIR).parent / 'work'
        self.tmp.mkdir(exist_ok=True)

    def write_config(self, data):
        config.CONFIG_FILE.write_text(json.dumps(data))

    def disk(self):
        return json.loads(config.CONFIG_FILE.read_text())

    def rpgrimoire(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = cli.main(list(argv))
            except SystemExit as exc:
                code = exc.code
        return code, out.getvalue() + err.getvalue()


class HostileCasefix(Quiet):
    """A downloaded MV/MZ game could make casefix append lines made of its own
    file names (for example `img/x$(command)`) to any file of the user."""

    def setUp(self):
        super().setUp()
        self.game = self.tmp / 'mv'
        (self.game / 'img').mkdir(parents=True)
        (self.game / 'img' / 'X$(echo PWNED)').touch()
        self.victim = self.tmp / 'bashrc'
        self.victim.write_text('# mine\n')

    def untouched(self):
        self.assertEqual(self.victim.read_text(), '# mine\n')

    def test_linked_registry_file_is_not_written(self):
        (self.game / '.rpgrimoire').mkdir()
        (self.game / casefix.REGISTRY).symlink_to(self.victim)
        messages = []
        self.assertEqual(casefix.apply(self.game, messages.append), 0)
        self.untouched()
        self.assertIn('refused', messages[0])

    def test_linked_registry_folder_is_not_written_or_deleted(self):
        outside = self.tmp / 'outside'
        outside.mkdir()
        (outside / 'links.rpgrimoire-case').write_text('keep\n')
        (self.game / '.rpgrimoire').symlink_to(outside)
        casefix.apply(self.game, lambda m: None)
        try:
            casefix.undo(self.game)
        except OSError:
            pass  # refusing loudly is the expected behaviour
        self.assertEqual((outside / 'links.rpgrimoire-case').read_text(), 'keep\n')

    def test_hard_linked_registry_is_not_written(self):
        (self.game / '.rpgrimoire').mkdir()
        os.link(self.victim, self.game / casefix.REGISTRY)
        casefix.apply(self.game, lambda m: None)
        self.untouched()

    def test_name_with_a_line_break_gets_no_unrecorded_link(self):
        (self.game / 'img' / 'A\nB').touch()
        casefix.apply(self.game, lambda m: None)
        self.assertFalse((self.game / 'img' / 'a\nb').is_symlink())
        (self.game / 'img' / 'C\nD').mkdir()
        (self.game / 'img' / 'C\nD' / 'Inside').touch()
        casefix.apply(self.game, lambda m: None)
        casefix.undo(self.game)
        self.assertEqual([p for p in self.game.rglob('*') if p.is_symlink()], [])


class PerKeyRecovery(Quiet):
    def test_one_bad_value_keeps_the_rest(self):
        self.write_config({'library_paths': ['/games/a'], 'scan_max_depth': 7,
                           'video': {'volume': 500, 'fullscreen': False}})
        before = config.CONFIG_FILE.read_bytes()
        cfg = config.load()
        self.assertEqual(cfg['library_paths'], ['/games/a'])
        self.assertEqual(cfg['scan_max_depth'], 7)
        self.assertEqual(cfg['video']['volume'], 100)
        self.assertFalse(cfg['video']['fullscreen'])
        self.assertTrue(any('video.volume' in p for p in self.problems))
        self.assertEqual(config.CONFIG_FILE.read_bytes(), before)
        copy = next(config.CONFIG_DIR.glob('config.rejected-*.json'))
        self.assertEqual(copy.read_bytes(), before)

    def test_bad_section_and_bad_list_entry(self):
        self.write_config({'wine': 5, 'library_paths': ['/games/a', 3], 'scan_max_depth': 2})
        cfg = config.load()
        self.assertEqual(cfg['wine'], config.DEFAULTS['wine'])
        self.assertEqual(cfg['library_paths'], ['/games/a'])
        self.assertEqual(cfg['scan_max_depth'], 2)

    def test_profile_keeps_its_good_settings(self):
        self.write_config({'profiles': {
            'g1': {'args': "'open", 'runner': 'wine', 'audio': {'convert': 'no'}},
            'g2': 7}, 'scan_max_depth': 2})
        cfg = config.load()
        self.assertEqual(cfg['profiles'], {'g1': {'runner': 'wine', 'audio': {}}})
        self.assertEqual(cfg['scan_max_depth'], 2)

    def test_clashing_shortcut_and_hotkey_reset_only_that_key(self):
        self.write_config({'ui': {'shortcuts': {'Search': 'F5', 'Scan': 'F5'}, 'theme': 'light'},
                           'cheats': {'cycle_speed': 'F8', 'hold_turbo': 'F8',
                                      'enable_cheats': True}})
        cfg = config.load()
        self.assertEqual(cfg['ui']['theme'], 'light')
        self.assertTrue(cfg['cheats']['enable_cheats'])
        self.assertNotEqual(cfg['cheats']['cycle_speed'], cfg['cheats']['hold_turbo'])
        keys = cfg['ui']['shortcuts']
        self.assertNotEqual(keys['Search'], keys['Scan'])

    def test_valid_hotkey_swap_survives_another_bad_value(self):
        self.write_config({'cheats': {'cycle_speed': 'F8', 'hold_turbo': 'F7'},
                           'scan_max_depth': -1})
        cfg = config.load()
        self.assertEqual((cfg['cheats']['cycle_speed'], cfg['cheats']['hold_turbo']), ('F8', 'F7'))

    def test_documented_trackers_setting_is_not_reported_as_unknown(self):
        self.write_config({'audio': {'trackers': 'native'}})
        config.load()
        self.assertEqual(self.problems, [])


class ConcurrentSaves(Quiet):
    def test_two_writers_keep_both_changes(self):
        config.load()
        first, second = config.load(), config.load()
        first['scan_max_depth'] = 9
        first['library_paths'].append('/games/first')
        config.save(first)
        second['ui']['theme'] = 'light'
        second['library_paths'].append('/games/second')
        config.save(second)
        disk = self.disk()
        self.assertEqual(disk['scan_max_depth'], 9)
        self.assertEqual(disk['ui']['theme'], 'light')
        self.assertIn('/games/first', disk['library_paths'])
        self.assertIn('/games/second', disk['library_paths'])

    def test_later_save_of_the_same_object_still_wins_and_removals_stay(self):
        config.load()
        mine, other = config.load(), config.load()
        other['ui']['theme'] = 'light'
        config.save(other)
        mine['scan_max_depth'] = 2
        config.save(mine)
        mine['ui']['theme'] = 'dark'     # I saw "light" after the merge
        mine['library_paths'].clear()
        config.save(mine)
        self.assertEqual(self.disk()['ui']['theme'], 'dark')
        self.assertEqual(self.disk()['library_paths'], [])
        other['scan_max_depth'] = 3
        config.save(other)
        self.assertEqual(self.disk()['library_paths'], [])

    def test_validated_copy_keeps_merging(self):
        """The settings windows save config.validate(deepcopy(cfg))."""
        import copy
        config.load()
        window, other = config.load(), config.load()
        other['scan_max_depth'] = 11
        config.save(other)
        draft = copy.deepcopy(window)
        draft['ui']['theme'] = 'light'
        config.save(config.validate(draft))
        self.assertEqual(self.disk()['scan_max_depth'], 11)

    def test_parallel_processes(self):
        config.load()
        code = ('import sys, time\nfrom pathlib import Path\nfrom rpgrimoire import config\n'
                'base = Path(sys.argv[1])\n'
                'config.CONFIG_DIR, config.CONFIG_FILE = base, base / "config.json"\n'
                'config.ensure_dirs = lambda: None\n'
                'cfg = config.load()\ntime.sleep(0.5)\n'
                "cfg['library_paths'].append(sys.argv[2])\nconfig.save(cfg)\n")
        jobs = [subprocess.Popen([sys.executable, '-c', code, str(config.CONFIG_DIR),
                                  f'/games/{i}'], cwd=ROOT / 'src') for i in range(4)]
        self.assertEqual([j.wait(60) for j in jobs], [0] * 4)
        self.assertLessEqual({f'/games/{i}' for i in range(4)}, set(self.disk()['library_paths']))

    def test_linked_config_and_library_stay_links(self):
        real = self.tmp / 'dotfiles.json'
        real.write_text('{}')
        config.CONFIG_FILE.symlink_to(real)
        cfg = config.load()
        cfg['scan_max_depth'] = 2
        config.save(cfg)
        self.assertTrue(config.CONFIG_FILE.is_symlink())
        self.assertEqual(json.loads(real.read_text())['scan_max_depth'], 2)
        index = self.tmp / 'library-on-another-disk.json'
        index.write_text('{"games": []}')
        config.LIBRARY_FILE.symlink_to(index)
        library.save_index([library.Game('a', '/x', 'x', 'rmxp')])
        self.assertTrue(config.LIBRARY_FILE.is_symlink())
        self.assertIn('"gid": "a"', index.read_text())

    @NOT_ROOT
    def test_unreadable_files_are_never_overwritten(self):
        library.save_index([library.Game('a', '/x', 'x', 'rmxp')])
        self.write_config({'scan_max_depth': 3})
        for path in (config.LIBRARY_FILE, config.CONFIG_FILE):
            path.chmod(0)
            self.addCleanup(path.chmod, 0o600)
        cfg = config.load()
        for write in (lambda: library.save_index(library.load_index()), lambda: config.save(cfg)):
            with self.assertRaises(OSError):
                write()
        for path in (config.LIBRARY_FILE, config.CONFIG_FILE):
            path.chmod(0o600)
        self.assertEqual([g.gid for g in library.load_index()], ['a'])
        self.assertEqual(self.disk()['scan_max_depth'], 3)


class LinkedGames(Quiet):
    def scan(self, *roots):
        return library.scan({**config.DEFAULTS, 'library_paths': [str(r) for r in roots]})

    def test_linked_game_folder_is_listed_under_its_link_name(self):
        real = fixtures.rm2k(self.tmp / 'disk' / 'v1.2')
        lib = self.tmp / 'lib'
        lib.mkdir()
        (lib / 'My Game').symlink_to(real)
        games = self.scan(lib)
        self.assertEqual([(g.name, g.path) for g in games], [('My Game', str(real.resolve()))])
        self.assertEqual(games[0].gid, library.make_gid(lib / 'My Game'))

    def test_loops_and_duplicates(self):
        lib = self.tmp / 'lib'
        real = fixtures.rm2k(lib / 'zz-real')
        (lib / 'aa-link').symlink_to(real)
        (lib / 'self').symlink_to(lib)
        (lib / 'sub').mkdir()
        (lib / 'sub' / 'up').symlink_to('..')
        (lib / 'sub' / 'root').symlink_to('/')
        (lib / 'broken').symlink_to(self.tmp / 'nowhere')
        (lib / 'circle').symlink_to(lib / 'circle')
        start = time.monotonic()
        games = self.scan(lib, lib / 'aa-link')
        self.assertLess(time.monotonic() - start, 10)
        self.assertEqual([(g.name, g.path) for g in games], [('zz-real', str(real.resolve()))])

    def test_link_from_outside_back_above_the_library_is_ignored(self):
        lib = self.tmp / 'home' / 'lib'
        lib.mkdir(parents=True)
        fixtures.rm2k(self.tmp / 'home' / 'private' / 'not-in-library')
        other = self.tmp / 'disk'
        other.mkdir()
        (other / 'up').symlink_to(self.tmp / 'home')
        (lib / 'disk').symlink_to(other)
        self.assertEqual(self.scan(lib), [])

    def test_two_folders_linking_each_other(self):
        lib = self.tmp / 'lib'
        for name, other in (('a', 'b'), ('b', 'a')):
            (lib / name).mkdir(parents=True)
            (lib / name / 'to-other').symlink_to(lib / other)
        fixtures.rm2k(lib / 'b' / 'game')
        self.assertEqual(len(self.scan(lib)), 1)


class HostileScan(Quiet):
    """One bad folder used to abort the scan of the whole library."""

    def setUp(self):
        super().setUp()
        self.lib = self.tmp / 'lib'
        fixtures.rm2k(self.lib / 'good')

    def names(self):
        return [g.name for g in library.scan_root(self.lib, 4, 1)]

    def test_deeply_nested_package_json(self):
        bad = self.lib / 'bad'
        (bad / 'js').mkdir(parents=True)
        (bad / 'js' / 'rpg_core.js').touch()
        (bad / 'package.json').write_text('[' * 100000)
        self.assertIn('good', self.names())

    @NOT_ROOT
    def test_folder_without_search_permission(self):
        bad = self.lib / 'bad'
        bad.mkdir()
        bad.chmod(0o600)
        self.addCleanup(bad.chmod, 0o700)
        self.assertEqual(self.names(), ['good'])

    def test_exe_with_unsupported_zip_header(self):
        bad = self.lib / 'bad'
        bad.mkdir()
        exe = bad / 'Game.exe'
        exe.write_bytes(b'\0' * (5 * 1024 * 1024))
        with zipfile.ZipFile(exe, 'a') as archive:
            archive.writestr('package.json', '{}')
        data = bytearray(exe.read_bytes())
        data[data.rfind(b'PK\x01\x02') + 6] = 99   # "version needed to extract"
        exe.write_bytes(data)
        self.assertEqual(self.names(), ['good'])

    def test_xyz_title_cannot_exhaust_memory(self):
        image = self.tmp / 'bomb.xyz'
        image.write_bytes(b'XYZ1' + struct.pack('<HH', 1, 1) + zlib.compress(bytes(50_000_000)))
        tracemalloc.start()
        try:
            self.assertIsNotNone(covers.decode_xyz(image))
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        self.assertLess(peak, 5_000_000)


class LibraryFields(Quiet):
    ROW = {'gid': 'a', 'path': '/x', 'name': 'x', 'engine': 'rmxp', 'rating': 5,
           'tags': ['rpg'], 'extra_fields': 'future'}

    def setUp(self):
        super().setUp()
        config.LIBRARY_FILE.parent.mkdir(parents=True, exist_ok=True)
        config.LIBRARY_FILE.write_text(json.dumps({'games': [self.ROW]}))

    def row(self):
        return json.loads(config.LIBRARY_FILE.read_text())['games'][0]

    def check(self):
        for key in ('rating', 'tags', 'extra_fields'):
            self.assertEqual(self.row().get(key), self.ROW[key], key)

    def test_load_and_save(self):
        library.save_index(library.load_index())
        self.check()

    def test_rescan_keeps_them_and_the_last_runner(self):
        old = library.load_index()
        old[0].runner = 'mkxpz'
        library.save_index(library.merge(old, [library.Game('a', '/x', 'x', 'rmxp')]))
        self.check()
        self.assertEqual(self.row()['runner'], 'mkxpz')

    def test_window_persist_takes_a_value_changed_by_a_newer_version(self):
        games = library.load_index()
        base = library.snapshot(games)
        config.LIBRARY_FILE.write_text(json.dumps({'games': [{**self.ROW, 'rating': 9}]}))
        library.persist(games, base)
        self.assertEqual(self.row()['rating'], 9)


class Commands(Quiet):
    def setUp(self):
        super().setUp()
        self.game = fixtures.rmxp(self.tmp / 'xp')
        self.gid = library.make_gid(self.game)
        library.save_index([library.Game(self.gid, str(self.game), 'xp game', 'rmxp')])

    def test_scan_makes_a_deleted_cover_again(self):
        self.write_config({'library_paths': [str(self.tmp)]})
        self.assertEqual(self.rpgrimoire('scan')[0], 0)
        cover = Path(next(g for g in library.load_index() if g.gid == self.gid).cover)
        cover.unlink()
        self.assertEqual(self.rpgrimoire('scan')[0], 0)
        self.assertTrue(cover.is_file())

    def test_backup_saves(self):
        (self.game / 'Save1.rxdata').write_bytes(b'save')
        code, out = self.rpgrimoire('backup-saves', 'xp game')
        self.assertEqual(code, 0, out)
        copy, = config.DATA_DIR.glob(f'save-backup-{self.gid}-*/saves/Save1.rxdata')
        self.assertEqual(copy.read_bytes(), b'save')
        self.assertEqual((self.game / 'Save1.rxdata').read_bytes(), b'save')

    def test_backup_saves_without_saves_or_with_a_linked_one(self):
        self.assertEqual(self.rpgrimoire('backup-saves', 'xp game')[0], 1)
        (self.game / 'Save1.rxdata').symlink_to(self.tmp / 'elsewhere')
        code, out = self.rpgrimoire('backup-saves', 'xp game')
        self.assertEqual(code, 1)
        self.assertIn('nothing was copied', out)

    def test_log_shows_only_the_last_launch_of_that_game(self):
        stamp = '2026-01-01 10:00:00 '
        head = f'{stamp}[{self.gid}] xp game: engine=rmxp movies=0 -> runner=mkxpz (x)\n'
        config.LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        config.LOG_FILE.write_text(
            head + f'OLD OUTPUT\n{stamp}[{self.gid}] exited with code 0\n'
            f'{stamp}audio: note before launch\n' + head +
            'NEW \x1b[31mOUTPUT\x1b]0;title\x07\n' f'{stamp}[{self.gid}] exited with code 3\n'
            f'{stamp}[bbbbbbbbbbbb] other: engine=rmvx movies=0 -> runner=wine (x)\nOTHER\n')
        code, out = self.rpgrimoire('log', 'xp game')
        self.assertEqual(code, 0, out)
        self.assertIn('audio: note before launch', out)
        self.assertIn('NEW OUTPUT', out)
        self.assertIn('code 3', out)
        for absent in ('OLD', 'OTHER', '\x1b', '\x07'):
            self.assertNotIn(absent, out)

    def test_run_last(self):
        other = fixtures.rmvx(self.tmp / 'vx')
        rows = library.load_index()
        rows.append(library.Game(library.make_gid(other), str(other), 'vx game', 'rmvx',
                                 last_played=50.0))
        rows[0].last_played = 100.0
        library.save_index(rows)
        code, out = self.rpgrimoire('run', '--last', '--dry-run')
        self.assertIn('xp game', out)
        self.assertEqual(self.rpgrimoire('run')[0], 2)
        self.assertEqual(self.rpgrimoire('run', 'xp game', '--last')[0], 2)


class Installer(Quiet):
    def test_mkxp_note_is_printed_without_an_aur_helper(self):
        fake = self.tmp / 'bin'
        fake.mkdir()
        for name in ('pacman', 'sudo'):
            (fake / name).write_text('#!/bin/sh\nexit 0\n')
            (fake / name).chmod(0o755)
        # `cat` prints the note; it is not in the restricted PATH.
        os.symlink(shutil.which('cat'), fake / 'cat')
        result = subprocess.run([shutil.which('bash'), str(ROOT / 'install.sh')],
                                env={'PATH': str(fake), 'HOME': str(self.tmp)},
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('mkxp-z has no package', result.stdout)


# The parts of mkxp-z's Audio that matter here (src/audio/audiostream.cpp):
# playing the current file at the same pitch only changes its level.
FAKE_AUDIO = r'''
module Audio
  class << self
    attr_reader :state, :se
    def stream(kind, name, volume = 100, pitch = 100, pos = 0)
      @state ||= {}
      old = @state[kind]
      restart = !(old && old[:on] && old[:name] == name && old[:pitch] == pitch)
      @state[kind] = {name: name, volume: volume, pitch: pitch, on: true,
                      starts: (old ? old[:starts] : 0) + (restart ? 1 : 0)}
    end
    def bgm_play(*a); stream(:bgm, *a); end
    def bgs_play(*a); stream(:bgs, *a); end
    def me_play(*a); stream(:me, *a); end
    def se_play(name, volume = 100, pitch = 100); (@se ||= []) << [name, volume]; end
    def bgm_stop; @state[:bgm][:on] = false; end
    def bgm_fade(ms); @state[:bgm][:on] = false; end
    def bgs_stop; @state[:bgs][:on] = false; end
    def bgs_fade(ms); @state[:bgs][:on] = false; end
    def __reset__; (@state || {}).each_value { |s| s[:on] = false }; end
  end
end
if ENV['NEW_MKXP'] == '1'   # mkxp-z 2.4.2: bgm_volume / bgm_set_volume
  module Audio
    @ratio = 100
    class << self
      def bgm_volume(track = nil); @ratio; end
      def bgm_set_volume(v, track = nil); @ratio = v; end
      def ratio; @ratio; end
    end
  end
end
'''

FAKE_GAME = r'''
module Graphics
  class << self
    attr_accessor :frame_rate
    def width; 544; end
    def height; 416; end
    def update; end
  end
end
Graphics.frame_rate = 40
module Input
  def self.pressex?(k); k == $key; end
end
$paint = []
Color = Struct.new(:red, :green, :blue, :alpha)
class Sprite
  attr_accessor :z, :bitmap, :visible
  def disposed?; false; end
end
class Bitmap
  def initialize(*); end
  def clear; $paint = []; end
  def draw_text(*a); $paint << [:text, a[4].to_s]; end
  def fill_rect(*a); $paint << [:box, a.last.to_a]; end
end
def tap_key(key); $key = key; Graphics.update; $key = nil; Graphics.update; end
'''

ALIASING_SCRIPT = r'''
class << Audio
  alias game_bgm_play bgm_play
  def bgm_play(*a); game_bgm_play(*a); end
  alias_method :game_se_play, :se_play
  def se_play(*a); game_se_play(*a); end
end
'''


@unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
class RubySpeedTool(Quiet):
    def ruby(self, script, env=()):
        code = FAKE_AUDIO + FAKE_GAME + script
        result = subprocess.run(['ruby', '-e', code], cwd=ROOT, capture_output=True, text=True,
                                env={**os.environ, **dict(env)}, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])
        return result.stderr

    def volume(self, script, new='0'):
        return self.ruby('''
ENV['RPGRIMOIRE_SPEED'] = 'v1:F7:F8:4x:0'
require './src/rpgrimoire/speed'
S = RPGrimoireSpeed
def quieter; S.go(:volume, 1); S.confirm; end
def louder; S.go(:volume, 0); S.confirm; end
def check(what); raise "#{what}: #{Audio.state.inspect} #{Audio.se.inspect}" unless yield; end
''' + script, {'NEW_MKXP': new})

    def test_menu_changes_music_and_effects_on_mkxp_240(self):
        log = self.volume('''
Audio.bgm_play('town', 80); Audio.bgs_play('rain', 50)
quieter; quieter
check('playing tracks') { Audio.state[:bgm][:volume] == 64 && Audio.state[:bgs][:volume] == 40 }
check('not restarted') { Audio.state[:bgm][:starts] == 1 }
Audio.se_play('hit', 100); Audio.me_play('win')
check('new sounds') { Audio.se.last == ['hit', 80] && Audio.state[:me][:volume] == 80 }
S.go(:volume)
check('level on screen') { S.instance_variable_get(:@list)[0].include?('80%') }
louder; louder
check('back to the game level') { Audio.state[:bgm][:volume] == 80 && Audio.state[:bgs][:volume] == 50 }
''')
        self.assertIn('videos are not affected', log)

    def test_stopped_music_stays_stopped(self):
        self.volume('''
Audio.bgm_play('town', 80); Audio.bgm_stop
Audio.bgs_play('rain', 80); Audio.bgs_fade(100)
quieter
check('stop') { !Audio.state[:bgm][:on] && !Audio.state[:bgs][:on] }
Audio.bgm_play('town', 80); Audio.__reset__
quieter
check('reset through Ruby') { !Audio.state[:bgm][:on] }
# Released mkxp-z builds: F12 raises from Graphics and stops audio in C++.
class RGSSReset < Exception; end
Audio.bgm_play('town', 80)
begin
  raise RGSSReset
rescue RGSSReset
  Audio.state.each_value { |s| s[:on] = false }
end
louder
check('native reset') { !Audio.state[:bgm][:on] }
''')

    def test_mkxp_242_uses_the_music_multiplier(self):
        self.volume('''
Audio.bgm_set_volume(50)
Audio.bgm_play('town', 80); Audio.bgs_play('rain', 80)
quieter
check('multiplier') { Audio.ratio == 45 && Audio.state[:bgm][:volume] == 80 }
check('bgs') { Audio.state[:bgs][:volume] == 72 }
check('the game still reads its own value') { Audio.bgm_volume == 50 }
Audio.bgm_set_volume(100)
check('composed') { Audio.ratio == 90 }
''', new='1')

    def test_aliasing_game_script_with_audio_map_and_volume(self):
        mapping = self.tmp / 'map.tsv'
        mapping.write_text('town\trpgrimoire_town.wav\n')
        script = '''
load './src/rpgrimoire/audio_map.rb'
ENV['RPGRIMOIRE_SPEED'] = 'v1:F7:F8:4x:0'
require './src/rpgrimoire/speed'
''' + ALIASING_SCRIPT + '''
Audio.bgm_play('town', 100); Audio.se_play('town', 100)
RPGrimoireSpeed.go(:volume, 1); RPGrimoireSpeed.confirm
raise Audio.state.inspect unless Audio.state[:bgm].values_at(:name, :volume) == ['rpgrimoire_town.wav', 90]
'''
        self.ruby(script, {'RPGRIMOIRE_AUDIO_MAP': str(mapping)})

    def test_aliasing_game_script_with_audio_map_alone(self):
        mapping = self.tmp / 'map.tsv'
        mapping.write_text('town\trpgrimoire_town.wav\n')
        self.ruby("load './src/rpgrimoire/audio_map.rb'\n" + ALIASING_SCRIPT + '''
Audio.bgm_play('town'); Audio.se_play('town')
raise Audio.state.inspect unless Audio.state[:bgm][:name] == 'rpgrimoire_town.wav'
''', {'RPGRIMOIRE_AUDIO_MAP': str(mapping)})

    def indicator(self, mode):
        self.ruby('''
ENV['RPGRIMOIRE_SPEED'] = 'v1:F7:F8:4x:1:F6:F10:0:%s:2'
require './src/rpgrimoire/speed'
def toast?; $paint.any? { |p| p[0] == :text && p[1].end_with?('x') }; end
def green?; $paint.any? { |p| p[0] == :box && p[1][0, 3] == [0, 240, 50] }; end
want = {'toolbar' => [true, false, true], 'toast' => [true, true, false],
        'both' => [true, true, true], 'off' => [false, false, false]}['%s']
tap_key(:F7)
hidden = toast?
tap_key(:F6); tap_key(:F7)
got = [hidden, toast?, green?]
raise "#{got} != #{want}" unless got == want
''' % (mode, mode))

    def test_speed_indicator_toolbar(self):
        self.indicator('toolbar')

    def test_speed_indicator_toast(self):
        self.indicator('toast')

    def test_speed_indicator_both_and_off(self):
        self.indicator('both')
        self.indicator('off')


@unittest.skipUnless(shutil.which('node'), 'requires node')
class NwSpeedTool(Quiet):
    def node(self, spec, script):
        harness = r'''
const assert=require('assert'),vm=require('vm'),fs=require('fs');
const h={};function el(){return {children:[],style:{},appendChild(n){this.children.push(n)}}}
const document={createElement:el,body:el()};
const AudioManager={bgmVolume:40,bgsVolume:20,meVolume:40,seVolume:0};
const window={AudioManager,Input:{},Utils:{},Graphics:{boxWidth:816,boxHeight:624},innerWidth:816,
  innerHeight:624,addEventListener(k,f){h[k]=f},SceneManager:{updateScene(){}}};
vm.runInNewContext(fs.readFileSync('src/rpgrimoire/speed.js','utf8')+"('SPEC')",
  {window,document,process,setTimeout(){return 0},clearTimeout(){}});
h.load();
function tap(...ks){for(const key of ks)for(const type of ['keydown','keyup'])
  h[type]({key,type,preventDefault(){},stopImmediatePropagation(){}})}
const [bar,toast]=document.body.children;
const green=()=>bar.children[4].style.cssText.includes('#15f047');
'''.replace('SPEC', spec)
        result = subprocess.run(['node', '-e', harness + script], cwd=ROOT, timeout=20,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])

    def test_volume_down_is_relative_to_the_player_options(self):
        self.node('v1:F7:F8:4x:1', '''
tap('F6','ArrowRight','ArrowRight','Enter','ArrowDown','Enter');
assert.deepStrictEqual([AudioManager.bgmVolume,AudioManager.bgsVolume,AudioManager.seVolume],[30,10,0]);
''')

    def test_speed_indicator(self):
        for mode, want in (('toolbar', [True, False, True]), ('toast', [True, True, False]),
                           ('both', [True, True, True]), ('off', [False, False, False])):
            with self.subTest(mode):
                self.node(f'v1:F7:F8:4x:1:F6:F10:0:{mode}:2', f'''
tap('F7'); const hidden=toast.textContent!=='';
tap('F6','F7');
assert.deepStrictEqual([hidden,toast.textContent!=='',green()],{json.dumps(want)});
''')


class PropertiesDialog(Quiet):
    @unittest.skipUnless(os.getenv('QT_QPA_PLATFORM') == 'offscreen', 'Qt offscreen only')
    def test_properties_save_keeps_the_window_settings_in_step(self):
        try:
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest('Qt unavailable')
        from rpgrimoire.gui_qt import Window
        from rpgrimoire.ui.settings import Properties
        app = QApplication.instance() or QApplication([])
        config.load()
        with patch.object(library, 'load_index', return_value=[]):
            window = Window(config.load())
        other = config.load()
        other['scan_max_depth'] = 12
        config.save(other)
        with patch.object(window, 'persist'):
            Properties(window, library.Game('a', '/tmp/a', 'Test', 'rmxp')).save()
        self.assertEqual(self.disk()['scan_max_depth'], 12)
        self.assertEqual(window.cfg['scan_max_depth'], 12)
        app.processEvents()
        window.close()

    @unittest.skipUnless(os.getenv('QT_QPA_PLATFORM') == 'offscreen', 'Qt offscreen only')
    def test_window_keeps_merging_after_reset_all(self):
        try:
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest('Qt unavailable')
        from rpgrimoire.gui_qt import Window
        from rpgrimoire.ui.settings import Settings
        app = QApplication.instance() or QApplication([])
        config.load()
        with patch.object(library, 'load_index', return_value=[]):
            window = Window(config.load())
        dialog = Settings(window)
        dialog.draft = json.loads(json.dumps(config.DEFAULTS))   # "Reset all"
        dialog.save()
        other = config.load()
        other['scan_max_depth'] = 12
        config.save(other)
        window.cfg['library_paths'].append('/games/new')         # "Add folder"
        config.save(window.cfg)
        self.assertEqual(self.disk()['scan_max_depth'], 12)
        self.assertIn('/games/new', self.disk()['library_paths'])
        app.processEvents()
        window.close()


if __name__ == '__main__':
    unittest.main()
