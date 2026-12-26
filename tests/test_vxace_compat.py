import tests  # noqa: F401  puts src/ on the path
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rpgrimoire import config, detect, runners, mkxp_errors


class NativeCompat(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.exe = self.root / 'mkxp-z'
        self.game = self.root / 'game'
        self.game.mkdir()

    def build(self, engine=detect.RMVXACE, **options):
        with patch.object(runners.provision, 'rtp_dirs', return_value={}):
            plan = runners.plan_mkxpz(self.game, engine, {'mkxp': options}, self.exe)
        return plan, json.loads((self.root / 'mkxp.json').read_text())

    def test_preload(self):
        plan, out = self.build()
        path = Path(out['preloadScript'][0])
        self.assertTrue(path.is_absolute() and path.is_file())
        self.assertEqual(plan.env['RPGRIMOIRE_FMOD_FALLBACK'], '1')
        self.assertEqual(list(self.game.iterdir()), [])

    def test_other_rgss(self):
        for engine in (detect.RMVX, detect.RMXP):
            self.assertNotIn('preloadScript', self.build(engine)[1])

    def test_disabled(self):
        self.assertNotIn('preloadScript', self.build(win32_compat=False)[1])
        self.assertEqual(self.build(fmod_fallback=False)[0].env['RPGRIMOIRE_FMOD_FALLBACK'], '0')

    def test_dry(self):
        runners.plan_mkxpz(self.game, detect.RMVXACE, {}, self.exe, dry=True)
        self.assertFalse((self.root / 'mkxp.json').exists())

    def test_session(self):
        path = self.root / 'log'
        path.write_bytes(b'Failed loading kernel32.dll: x\n')
        messages = []
        with patch.object(config, 'LOG_FILE', path), patch('sys.stderr'):
            mkxp_errors.diagnose(path.stat().st_size, 'abc', messages.append)
            self.assertFalse(messages)
            mkxp_errors.diagnose(0, 'abc', messages.append)
            self.assertIn('rpgrimoire run abc --runner wine', messages[0])
            self.assertTrue(mkxp_errors.ERROR.search(b'Failed loading user32: x'))
            self.assertFalse(mkxp_errors.ERROR.search(b'Failed loading libfoo.so: x'))

    @unittest.skipUnless(shutil.which('ruby'), 'install ruby for preload smoke test')
    def test_ruby_preload(self):
        scenario = r"""
module Graphics
  class << self
    attr_accessor :fullscreen, :scale
    def update; end
  end
end
module Input
  def self.trigger?(key); key == :F5; end
  def self.pressex?(key); key == 65; end
end
module Audio
  def self.bgm_play; :native; end
end
class Win32API
  def self.new(dll, *)
    return :native if dll == 'libok.so'
    raise 'Failed loading ' + dll
  end
end
ENV['RPGRIMOIRE_FMOD_FALLBACK'] = '1'
f = 'Win32API LoadLibrary fmodex.dll System_Create'
z = 'Win32API CreateWindowEx zeus_fullscreen_update Graphics.load_fullscreen_settings'
$RGSS_SCRIPTS = [[1,'FModEx Library',nil,f],[2,'Fullscreen',nil,z],[3,'Main',nil,f]]
load ARGV.fetch(0)
raise unless $RGSS_SCRIPTS[0][3].empty? && Audio.bgm_play == :native
raise unless $RGSS_SCRIPTS[2][3] == f
eval($RGSS_SCRIPTS[1][3])
Graphics.update
raise unless Graphics.fullscreen
raise unless Win32API.new('libok.so','a') == :native
raise unless Win32API.new('USER32.dll','GetAsyncKeyState').Call(65) == -32768
buf = 0.chr * 256
Win32API.new('user32','GetKeyboardState').call(buf)
raise unless buf.getbyte(65) == 128 && buf.getbyte(66) == 0
begin
  Win32API.new('kernel32.dll', 'LoadLibrary')
  raise 'not rejected'
rescue RuntimeError => e
  raise unless e.message.include?('Failed loading')
end
"""
        proc = subprocess.run(['ruby', '-e', scenario, self.build()[1]['preloadScript'][0]],
                              capture_output=True, text=True, timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stderr)
