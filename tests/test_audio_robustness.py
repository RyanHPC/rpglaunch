"""Audio bugs found by reading and running the audio pipeline.

Every test here failed on the code before the matching fix.
"""
import tests  # noqa: F401  puts src/ on the path
import errno
import io
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from rpgrimoire import asset_names, audio, cli, config, easy_backend, launcher, library, runners

RUBY_DIR = Path(runners.__file__).parent


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / 'Game'
        self.session = self.base / 'session'
        self.session.mkdir()
        self.logs = []
        self.cfg = config._copy(config.DEFAULTS)
        self.cfg['audio']['auto_soundfont'] = False
        cache = patch.object(config, 'CACHE_DIR', self.base / 'cache')
        cache.start()
        self.addCleanup(cache.stop)
        self.wav = self.base / 'rpgrimoire_fake.wav'
        self.wav.write_bytes(b'RIFF' + bytes(60))

    def put(self, rel, data=b'x'):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def scan(self, runner='mkxpz', session=True):
        engine = 'rmxp' if runner == 'mkxpz' else 'rm2k'
        return audio.scan(self.root, engine, runner, self.cfg, self.logs.append,
                          self.session if session else None)


class Names(Base):
    def test_fullwidth_space_name_is_converted_for_mkxpz(self):
        # U+3000 is a space separator: str.isprintable() is False for it.
        self.put('Audio/BGM/戦闘\u3000テーマ.wma')
        with patch.object(audio, 'probe', return_value='wmav2'), \
                patch.object(audio, 'convert', return_value=self.wav):
            overlay = self.scan()
        self.assertEqual(set(overlay), {'_audio_root'}, self.logs)
        mapping = (self.session / 'map.tsv').read_text(encoding='utf8')
        self.assertIn('Audio/BGM/戦闘\u3000テーマ.wma\t', mapping)
        self.assertNotIn('invalid name', str(self.logs))

    def test_fullwidth_space_name_is_converted_for_easyrpg(self):
        self.put('Music/戦闘\u3000テーマ.wma')
        with patch.object(audio, 'probe', return_value='wmav2'), \
                patch.object(audio, 'convert', return_value=self.wav):
            overlay = self.scan('easyrpg')
        self.assertTrue((overlay['_project'] / 'Music/戦闘\u3000テーマ.wav').is_symlink())

    def test_control_characters_and_backslashes_are_still_rejected(self):
        for name in ('a\tb', 'a\nb', 'a\\b', 'a\u2028b', 'a\udc83b'):
            self.assertFalse(audio.usable_name(name), repr(name))
        for name in ('a b', 'a\u3000b', 'a\u00a0b', 'ほげ', 'Thème'):
            self.assertTrue(audio.usable_name(name), repr(name))

    def test_cp932_alias_with_fullwidth_space(self):
        raw = 'テスト\u3000曲'.encode('cp932').decode('cp437').encode('utf8')
        self.assertIn('テスト\u3000曲', asset_names.candidates(raw))


class CodecRecord(Base):
    def probe_twice(self, damage):
        self.put('Audio/SE/a.wav')
        with patch.object(audio, 'probe', return_value='adpcm_ms'), \
                patch.object(audio, 'convert', return_value=self.wav):
            self.scan()
        record, = (config.CACHE_DIR / 'audio/v1').glob('*.codec')
        damage(record)
        session = self.base / 'second'
        session.mkdir()
        with patch.object(audio, 'probe', return_value='adpcm_ms') as probe, \
                patch.object(audio, 'convert', return_value=self.wav):
            overlay = audio.scan(self.root, 'rmxp', 'mkxpz', self.cfg, self.logs.append, session)
        return record, probe, overlay

    def test_empty_record_is_probed_again(self):
        record, probe, overlay = self.probe_twice(lambda r: r.write_text(''))
        probe.assert_called_once()
        self.assertEqual(record.read_text(), 'adpcm_ms')
        self.assertTrue(overlay)

    def test_record_with_invalid_utf8_does_not_abort_the_scan(self):
        record, probe, overlay = self.probe_twice(lambda r: r.write_bytes(b'\xff\xfe\x80'))
        self.assertEqual(record.read_text(), 'adpcm_ms')
        self.assertTrue(overlay)

    def test_good_record_is_still_used(self):
        record, probe, overlay = self.probe_twice(lambda r: None)
        probe.assert_not_called()
        self.assertTrue(overlay)


class Leftovers(Base):
    def setUp(self):
        super().setUp()
        self.cache = config.CACHE_DIR
        (self.cache / 'audio/v1').mkdir(parents=True)

    def age(self, path, seconds):
        stamp = time.time() - seconds
        os.utime(path, (stamp, stamp))

    def finished_pid(self):
        done = subprocess.Popen([sys.executable, '-c', 'pass'])
        done.wait()
        return done.pid

    def test_stale_converter_scratch_is_removed_and_fresh_one_kept(self):
        old, new = self.cache / 'audio/v1/tmpold', self.cache / 'audio/v1/tmpnew'
        for folder in (old, new):
            folder.mkdir()
            (folder / 'out.wav').write_bytes(b'x' * 100)
        self.age(old, 7200)
        audio.sweep(self.cache)
        self.assertFalse(old.exists())
        self.assertTrue(new.exists())

    def test_sweep_keeps_converted_files_and_codec_records(self):
        keep = [self.cache / 'audio/v1/rpgrimoire_abc.wav', self.cache / 'audio/v1/abc.codec']
        for item in keep:
            item.write_bytes(b'x' * 100)
            self.age(item, 10 ** 7)
        audio.sweep(self.cache)
        self.assertTrue(all(item.exists() for item in keep))

    def test_dead_session_is_removed_but_never_follows_links_into_the_game(self):
        game_file = self.put('Music/song.mid', b'original')
        dead = self.cache / 'session-dead'
        (dead / 'project/Music').mkdir(parents=True)
        (dead / 'project/Music/song.mid').symlink_to(game_file)
        (dead / audio.OWNER).write_text(str(self.finished_pid()))
        audio.sweep(self.cache)
        self.assertFalse(dead.exists())
        self.assertEqual(game_file.read_bytes(), b'original')

    def test_live_session_survives_even_when_old(self):
        live = self.cache / 'session-live'
        live.mkdir()
        (live / audio.OWNER).write_text(str(os.getpid()))
        self.age(live, 10 ** 7)
        audio.sweep(self.cache)
        self.assertTrue(live.exists())

    def test_session_without_marker_goes_only_after_a_day(self):
        young, old = self.cache / 'session-young', self.cache / 'session-old'
        young.mkdir()
        old.mkdir()
        self.age(old, 3 * 86400)
        audio.sweep(self.cache)
        self.assertTrue(young.exists())
        self.assertFalse(old.exists())

    def test_launcher_sweeps_dead_sessions_and_marks_its_own(self):
        dead = self.cache / 'session-dead'
        dead.mkdir()
        (dead / audio.OWNER).write_text(str(self.finished_pid()))
        self.put('Audio/SE/a.wav')
        game = library.Game('id', str(self.root), 'XP', 'rmxp')
        seen = []

        def started(argv, cwd, env, **kwargs):
            owners = list(self.cache.glob('session-*/' + audio.OWNER))
            seen.append([o.read_text() for o in owners])
            return Mock(wait=lambda: 0)

        (self.base / 'mkxp.json').write_text('old')
        with patch.object(config, 'ensure_dirs'), patch.object(config, 'STATE_DIR', self.base), \
                patch.object(config, 'LOG_FILE', self.base / 'run.log'), \
                patch.object(launcher, 'available_runners', return_value={'mkxpz': self.base / 'mkxp-z'}), \
                patch.object(audio, 'probe', return_value='adpcm_ms'), \
                patch.object(audio, 'convert', return_value=self.wav), \
                patch.object(launcher.subprocess, 'Popen', side_effect=started):
            self.assertEqual(launcher.run(game, self.cfg), 0)
        self.assertFalse(dead.exists())
        self.assertEqual(seen, [[str(os.getpid())]])
        self.assertEqual(list(self.cache.glob('session-*')), [])


class Links(Base):
    def test_hard_link_failure_falls_back_to_a_symlink(self):
        self.put('Audio/SE/a.wav')
        self.wav.write_bytes(b'RIFF' + bytes(100))
        with patch.object(audio, 'probe', return_value='adpcm_ms'), \
                patch.object(audio, 'convert', return_value=self.wav), \
                patch.object(audio.os, 'link', side_effect=OSError(errno.EXDEV, 'cross-device')):
            overlay = self.scan()
        self.assertEqual(set(overlay), {'_audio_root'})
        link = self.session / self.wav.name
        self.assertTrue(link.is_symlink())
        self.assertEqual(link.read_bytes(), self.wav.read_bytes())


class Force(Base):
    def test_force_ignores_case_and_separators(self):
        self.put('Audio/BGM/Song.OGG')
        self.cfg['audio']['force'] = ['audio\\bgm\\song.ogg']
        with patch.object(audio, 'probe', return_value='vorbis'), \
                patch.object(audio, 'convert', return_value=self.wav) as convert:
            overlay = self.scan()
        convert.assert_called_once()
        self.assertEqual(set(overlay), {'_audio_root'})
        self.assertIn('forced conversion', str(self.logs))

    def test_force_entry_that_matches_nothing_is_reported(self):
        self.put('Audio/BGM/Song.ogg')
        self.cfg['audio']['force'] = ['Audio/BGM/Sogn.ogg']
        with patch.object(audio, 'probe', return_value='vorbis'):
            self.assertFalse(self.scan())
        self.assertTrue(any('force' in m and 'sogn' in m for m in self.logs), self.logs)


class SoundFont(Base):
    def test_missing_configured_bank_falls_back_to_automatic_lookup(self):
        font = self.base / 'GeneralUser.sf2'
        font.write_bytes(b'RIFF')
        self.cfg['audio']['auto_soundfont'] = True
        self.cfg['soundfont'] = str(self.base / 'unplugged/Bank.sf2')
        with patch.object(runners, 'SF_DIRS', (self.base,)):
            self.assertEqual(runners.soundfont(self.cfg), str(font))
            self.assertIn('does not exist', runners.soundfont_problem(self.cfg))
            self.assertIn('automatically', runners.soundfont_problem(self.cfg))

    def test_audio_check_names_the_broken_setting(self):
        self.cfg['soundfont'] = str(self.base / 'Bank.sf3')
        (self.base / 'Bank.sf3').write_bytes(b'RIFF')
        self.put('Audio/SE/a.wav')
        self.scan(session=False)
        text = '\n'.join(self.logs)
        self.assertIn('warning: soundfont', text)
        self.assertIn('is not a .sf2 file', text)
        self.assertIn('no SoundFont', text)

    def test_valid_or_unset_bank_has_no_warning(self):
        self.assertEqual(runners.soundfont_problem(self.cfg), '')
        font = self.base / 'ok.sf2'
        font.write_bytes(b'RIFF')
        self.cfg['soundfont'] = str(font)
        self.assertEqual(runners.soundfont_problem(self.cfg), '')
        self.assertEqual(runners.soundfont(self.cfg), str(font))

    def test_doctor_reports_audio_prerequisites(self):
        self.cfg['soundfont'] = str(self.base / 'gone.sf2')
        lines = '\n'.join(cli._doctor_audio_lines(self.cfg, {'ffmpeg': None, 'ffprobe': Path('/x')}))
        self.assertIn('does not exist', lines)
        self.assertIn('ffmpeg missing', lines)
        self.assertNotIn('ffprobe missing', lines)


class EasyRpgOutput(unittest.TestCase):
    def watch(self, data):
        messages = []
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(easy_backend, 'installed', return_value=True), \
                (Path(tmp) / 'log').open('w') as fh:
            proc = type('Proc', (), {'stdout': io.BytesIO(data)})()
            easy_backend.monitor(proc, fh, 'id', messages.append)
        return messages

    def test_music_format_failures_count_as_sound_failures(self):
        # Player source, audio_generic.cpp: "Couldn't play BGM {}. Format not supported"
        messages = self.watch(b"Warning: Couldn't play BGM Theme. Format not supported\n" * 3)
        self.assertEqual(len(messages), 1, messages)
        self.assertIn('3 sound failures', messages[0])

    def test_sound_and_music_failures_add_up_and_other_warnings_do_not(self):
        messages = self.watch(b"Warning: Sound Bow: Format not supported\n"
                              b"Warning: Couldn't play BGM Theme. Format not supported\n"
                              b"Warning: Couldn't play BGM Theme: File not readable\n"
                              b"Warning: Sound Hit: Format not supported\n")
        self.assertEqual(len(messages), 1, messages)

    def test_unrelated_warnings_are_not_counted(self):
        self.assertFalse(self.watch(b"Warning: Couldn't play BGM Theme: File not readable\n" * 5))


@unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
class RubyShim(Base):
    def test_invalid_encoding_name_is_passed_through(self):
        # tr/sub raise ArgumentError for bytes that are invalid in the encoding.
        mapping = self.base / 'map.tsv'
        mapping.write_text('Audio/SE/ok.wav\trpgrimoire_ok.wav\nAudio/SE/ok\trpgrimoire_ok.wav\n', encoding='utf8')
        script = r'''
$calls = []
module Audio
  def self.se_play(name, *args); $calls << name; end
end
load ARGV[0]
bad = "Audio/SE/\xff\xfe".dup.force_encoding('UTF-8')
Audio.se_play(bad, 100)
Audio.se_play('Audio\\SE\\OK', 100)
Audio.se_play('./audio/se/ok.WAV', 100)
Audio.se_play('Audio/SE/other', 100)
abort($calls.inspect) unless $calls == [bad, 'rpgrimoire_ok.wav', 'rpgrimoire_ok.wav', 'Audio/SE/other']
'''
        result = subprocess.run(['ruby', '-e', script, str(RUBY_DIR / 'audio_map.rb')],
                                env={**os.environ, 'RPGRIMOIRE_AUDIO_MAP': str(mapping)},
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
