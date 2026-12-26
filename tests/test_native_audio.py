import tests  # noqa: F401  puts src/ on the path
import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from rpgrimoire import audio, cli, config, detect, launcher, library, runners

RUBY = Path(runners.__file__).parent


class NativeAudio(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / 'Game'
        self.sound = self.root / 'AuDio/Se/Bow2.WAV'
        self.sound.parent.mkdir(parents=True)
        self.session = self.base / 'session'
        self.session.mkdir()
        self.logs = []
        self.cfg = config._copy(config.DEFAULTS)
        self.cfg['audio']['auto_soundfont'] = False
        cache = patch.object(config, 'CACHE_DIR', self.base / 'cache')
        cache.start()
        self.addCleanup(cache.stop)

    def scan(self, runner='mkxpz', checking=False):
        return audio.scan(self.root, 'rmxp' if runner == 'mkxpz' else 'rm2k',
                          runner, self.cfg, self.logs.append, None if checking else self.session)

    def test_default_all_generations(self):
        for engine, version in detect.RGSS_VERSION.items():
            plan = runners.plan_mkxpz(self.root, engine, self.cfg, self.base / 'mkxp-z')
            conf = json.loads((self.base / 'mkxp.json').read_text())
            self.assertEqual(conf['rgssVersion'], version)
            self.assertTrue(conf['preloadScript'][0].endswith('vxace_compat.rb'))
            self.assertEqual(plan.env['RPGRIMOIRE_FMOD_FALLBACK'], '1')
        self.cfg['mkxp']['legacy_rgss'] = False
        self.assertFalse(runners.compat('rmxp', self.cfg['mkxp']))
        self.assertTrue(runners.compat('rmvxace', self.cfg['mkxp']))

    def test_sf2_and_encoding(self):
        font = self.base / 'GeneralUser.sf2'
        font.touch()
        with patch.object(runners, 'SF_DIRS', (self.base,)):
            self.assertFalse(runners.soundfont(self.cfg))
            self.assertEqual(runners.soundfont(config.DEFAULTS), str(font))
            self.cfg['easyrpg']['encoding'] = '932'
            self.assertEqual(runners.plan_easyrpg(self.root, self.cfg, 'player').argv[1:], ['--encoding', '932'])

    def test_cli_no_writes(self):
        (self.root / 'Game.rgssad').touch()
        self.sound.write_bytes(b'RIFF' + bytes(4) + b'WAVEfmt ' + bytes(4) + b'\x11' + bytes(15))
        out = io.StringIO()
        with patch.object(config, 'load', return_value=self.cfg), patch.object(library, 'load_index', return_value=[]), \
                patch.object(launcher, 'available_runners', return_value={'mkxpz': 'mkxp-z'}), \
                patch.object(launcher, 'run') as run, contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(['audio-check', str(self.root)]), 0)
            run.assert_not_called()
        self.assertIn('adpcm_ima_wav', out.getvalue())
        self.assertFalse(config.CACHE_DIR.exists())

    def test_no_ambiguous_alias(self):
        self.sound.touch()
        self.sound.with_name('bow2.mp3').touch()
        with patch.object(audio, 'probe') as probe:
            self.assertFalse(self.scan())
            probe.assert_not_called()
        self.assertIn('ambiguous extensionless references; preserved', str(self.logs))

    def test_disabled(self):
        self.cfg['audio']['convert'] = False
        self.sound.touch()
        self.assertFalse(self.scan())
        self.assertFalse(config.CACHE_DIR.exists())

    def test_failure_preserves_source(self):
        self.sound.write_bytes(b'bad')
        with patch.object(audio, 'probe', return_value='adpcm_ms'), patch.object(audio.movies, '_run', return_value=None):
            self.assertFalse(self.scan())
        self.assertEqual(self.sound.read_bytes(), b'bad')
        self.assertIn('keeping', str(self.logs))

    def test_easy_project(self):
        src = self.root / 'Music/test.wma'
        src.parent.mkdir()
        src.write_bytes(b'original')
        wav = self.base / 'test.wav'
        wav.write_bytes(b'converted')
        with patch.object(audio, 'probe', return_value='wmav2'), patch.object(audio, 'convert', return_value=wav):
            overlay = self.scan('easyrpg')
        plan = runners.plan_easyrpg(self.root, overlay, 'player')
        self.assertEqual(plan.argv[-2:], ['--save-path', str(self.root)])
        self.assertEqual((Path(plan.argv[-3]) / 'Music/test.wav').read_bytes(), b'converted')
        self.assertEqual(src.read_bytes(), b'original')
        self.assertFalse(src.with_suffix('.wav').exists())

    def test_supervised_session(self):
        self.sound.touch()
        wav = self.base / 'rpgrimoire_test.wav'
        wav.touch()
        game = library.Game('id', str(self.root), 'XP', 'rmxp')
        original = self.base / 'mkxp.json'
        original.write_text('old config')
        sessions = []

        def started(argv, cwd, env, **kwargs):
            from unittest.mock import Mock
            mapping = Path(env['RPGRIMOIRE_AUDIO_MAP'])
            sessions.append(mapping.parent)
            self.assertTrue(mapping.is_file())
            self.assertEqual(json.loads(original.read_text())['RTP'][0], str(mapping.parent))
            return Mock(wait=lambda: 0)

        config.CACHE_DIR.mkdir()
        with patch.object(config, 'ensure_dirs'), patch.object(config, 'STATE_DIR', self.base), \
                patch.object(config, 'LOG_FILE', self.base / 'run.log'), \
                patch.object(launcher, 'available_runners', return_value={'mkxpz': self.base / 'mkxp-z'}), \
                patch.object(audio, 'probe', return_value='adpcm_ms'), patch.object(audio, 'convert', return_value=wav), \
                patch.object(launcher.subprocess, 'Popen', side_effect=started):
            self.assertEqual(launcher.run(game, self.cfg), 0)
        self.assertFalse(sessions[0].exists())
        self.assertEqual(original.read_text(), 'old config')
        self.assertTrue(wav.exists())

    def test_ogg_profiles(self):
        self.sound.write_bytes(b'OggS' + bytes(22) + bytes([1, 30]) + b'\x01vorbis' + bytes(4) + bytes([2]))
        self.assertEqual(audio.probe(self.sound, None), 'vorbis')
        self.assertTrue(audio.classify('wav', 'vorbis', 'mkxpz')[0])

    def test_profiles(self):
        self.assertFalse(audio.classify('ogg', 'opus', 'easyrpg')[0])
        self.assertTrue(audio.classify('ogg', 'opus', 'mkxpz')[0])
        self.assertFalse(audio.classify('m4a', 'aac', 'nwjs')[0])
        self.assertFalse(audio.classify('wma', 'wmav2', 'wine')[0])

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'requires ffmpeg')
    def test_adpcm_pcm_and_cache(self):
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'anullsrc', '-t', '0.15',
                        '-c:a', 'adpcm_ima_wav', str(self.sound)], check=True)
        original = self.sound.read_bytes()
        self.assertEqual(audio.probe(self.sound, 'ffprobe'), 'adpcm_ima_wav')
        overlay = self.scan()
        self.assertEqual(self.sound.read_bytes(), original)
        wav = next(overlay['_audio_root'].glob('*.wav'))
        with wave.open(str(wav)) as stream:
            self.assertEqual(stream.getsampwidth(), 2)
            self.assertGreater(stream.getnframes(), 0)
        self.session = self.base / 'second'
        self.session.mkdir()
        with patch.object(audio.movies, '_run', side_effect=AssertionError):
            self.assertTrue(self.scan())
        self.assertIn('audio: cache', str(self.logs))

    @unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
    def test_ruby_audio(self):
        self.sound.touch()
        wav = self.base / 'rpgrimoire_test.wav'
        wav.touch()
        with patch.object(audio, 'probe', return_value='adpcm_ms'), patch.object(audio, 'convert', return_value=wav):
            cfg = {**self.cfg, **self.scan()}
        cfg['mkxp']['win32_compat'] = False
        plan = runners.plan_mkxpz(self.root, 'rmxp', cfg, self.base / 'mkxp-z')
        conf = json.loads((self.base / 'mkxp.json').read_text())
        self.assertEqual(conf['RTP'][0], str(self.session))
        subprocess.run(['ruby', '-e', r'''
module Audio
  def self.se_play(*args); args; end
end
load ARGV.first
raise unless Audio.se_play('Audio\\SE\\bow2', 75, 100) == ['rpgrimoire_test.wav', 75, 100]
raise unless Audio.se_play('Audio/SE/Bow2.wav') == ['rpgrimoire_test.wav']
raise unless Audio.se_play('Other') == ['Other']
''', conf['preloadScript'][0]], env=plan.env, check=True, capture_output=True)

    @unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
    def test_no_miniffi_and_numeric_input(self):
        subprocess.run(['ruby', '-e', r'''
module Graphics
  class << self
    attr_accessor :fullscreen, :scale
    def update; end
  end
end
module Input
  F5, F6 = 25, 26
  def self.trigger?(n); n == 25; end
end
$RGSS_SCRIPTS = [[0,'Main',nil,'unchanged']]
load ARGV.first
eval(RPGrimoireCompat::FULLSCREEN)
Graphics.update
raise unless Graphics.fullscreen
raise unless Win32API.new('kernel32.dll','GetTickCount').Call.is_a?(Integer)
raise unless Win32API.new('winmm','timeGetTime').call.is_a?(Integer)
%w[gdi32 shell32 advapi32 kernel32].each do |dll|
  begin
    Win32API.new(dll,'Unsupported')
    raise 'accepted'
  rescue RuntimeError => e
    raise unless e.message.include?(dll + '!unsupported')
  end
end
''', str(RUBY / 'vxace_compat.rb')], check=True, capture_output=True)
