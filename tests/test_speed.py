import tests  # noqa: F401  puts src/ on the path
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from rpgrimoire import cheats, config, profiles, runners, easy_backend


class Speed(unittest.TestCase):
    def test_legacy_and_profile(self):
        cfg = config.validate({'future': 4, 'profiles': {'game': {'cheats': {
            'enable_cheats': True, 'hold_turbo': 'Tab'}}}})
        self.assertIsNone(cheats.contract(cfg))
        self.assertEqual(cheats.contract(profiles.apply(cfg, 'game')), 'v1:F7:Tab:4x:1')
        self.assertIsNone(cheats.contract(profiles.apply(cfg, 'other')))
        for bad in ({'cycle_speed': 'F8'}, {'turbo_factor': '8x'}, {'enable_cheats': 1}):
            with self.assertRaises(ValueError):
                config.validate({'profiles': {'g': {'cheats': bad}}})

    def test_plans(self):
        with tempfile.TemporaryDirectory() as folder:
            game = Path(folder) / 'My Game'
            game.mkdir()
            exe = Path(folder) / 'mkxp-z'
            cfg = config.validate({})
            for enabled in (False, True):
                cfg['cheats']['enable_cheats'] = enabled
                for engine in ('rmxp', 'rmvx', 'rmvxace'):
                    plan = runners.plan_mkxpz(game, engine, cfg, exe)
                    data = json.loads(exe.with_name('mkxp.json').read_text())
                    self.assertEqual('speed.rb' in str(data.get('preloadScript')), enabled)
                    if enabled:
                        self.assertEqual(plan.env['RPGRIMOIRE_SPEED'], 'v1:F7:F8:4x:1')
                self.assertFalse(list(game.iterdir()))
            self.assertNotIn('--test-play', runners.plan_easyrpg(game, cfg, 'player').argv)
            cfg['cheats']['test_play'] = True
            self.assertIn('--test-play', runners.plan_easyrpg(game, cfg, 'player').argv)
            with patch.object(easy_backend, 'sandbox', return_value=(['flatpak','run',easy_backend.APP], 'ok')):
                plan = runners.plan_easyrpg(game, cfg, easy_backend.Flatpak('flatpak', '1'))
                self.assertEqual(plan.argv[-1], '--test-play')

    def test_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'Game'
            (root / 'www/save').mkdir(parents=True)
            self.assertIsNone(cheats.backup(root, tmp))
            for name in ('Save01.rvdata2', 'www/save/file1.rpgsave', 'Save01.lsd'):
                (root / name).write_bytes(b'save')
            (root / 'System.rxdata').touch()
            target = cheats.backup(root, tmp)
            self.assertEqual((target / 'www/save/file1.rpgsave').read_bytes(), b'save')
            self.assertFalse((target / 'System.rxdata').exists())
            self.assertEqual((root / 'Save01.lsd').read_bytes(), b'save')
            (root / 'Save02.lsd').symlink_to(root / 'Save01.lsd')
            with self.assertRaises(ValueError):
                cheats.backup(root, tmp)

    def test_overlay(self):
        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder) / 'My Game'
            src.mkdir()
            pkg = src / 'package.json'
            text = '{"main":"index.html"}'
            pkg.write_text(text)
            (src / 'index.html').touch()
            with self.assertRaises(ValueError):
                cheats.nw_overlay(src, folder, '')
            (src / 'save').mkdir()
            dst = cheats.nw_overlay(src, folder, 'v1:F7:F8:4x:1')
            self.assertEqual(pkg.read_text(), text)
            self.assertTrue((dst / 'save').samefile(src / 'save'))
            self.assertTrue((dst / json.loads((dst / pkg.name).read_text())['inject_js_end']).is_file())
            self.assertFalse((src / 'rpgrimoire-speed.js').exists())
            (src / 'rpgrimoire-speed.js').write_text('original')
            with self.assertRaises(FileExistsError):
                cheats.nw_overlay(src, folder, '')
            self.assertEqual((src / 'rpgrimoire-speed.js').read_text(), 'original')

    @unittest.skipUnless(shutil.which('ruby'), 'Ruby unavailable')
    def test_ruby(self):
        subprocess.run(['ruby', '-e', '''
module Graphics
  class << self
    attr_accessor :frame_rate
    def update; :ok; end
  end
end
module Input
  def self.pressex?(k); $keys.include?(k); end
end
Graphics.frame_rate = 40
ENV['RPGRIMOIRE_SPEED'] = 'v1:F7:F8:4x:0'
require_relative 'src/rpgrimoire/speed'
[[[],40],[[:F7],80],[[:F7],80],[[:F8],160],[[],80],[[:F7],120],
 [[],120],[[:F7],160],[[],160],[[:F7],40]].each do |keys,expected|
  $keys = keys
  raise unless Graphics.update == :ok && Graphics.frame_rate == expected
end
Graphics.frame_rate = 60
$keys = [:F8]; Graphics.update; raise unless Graphics.frame_rate == 240
$keys = []; Graphics.update; raise unless Graphics.frame_rate == 60
'''], check=True, cwd=Path(__file__).resolve().parents[1])

    @unittest.skipUnless(shutil.which('node'), 'Node unavailable')
    def test_node(self):
        js = Path(cheats.__file__).with_name('speed.js').read_text()
        subprocess.run(['node','-e', '''
const assert = require('assert'), handlers = {};
let n = 0;
const m = {_scene: {}, _sceneStarted:true, updateScene(){n++}, updateInputData(){}};
const window = {SceneManager:m, Input:{}, addEventListener(k,f){handlers[k]=f}};
''' + js + '''('v1:F7:F8:4x:0');
handlers.load();
function send(key,type='keydown'){handlers[type]({type,key,preventDefault(){},stopImmediatePropagation(){}})}
function expect(count){n=0; m.updateScene(); assert.equal(n,count)}
expect(1); send('F7'); send('F7'); expect(2); send('F8'); expect(4);
send('F8','keyup'); expect(2); send('F8'); handlers.blur(); expect(2);
m._sceneStarted=false; expect(1); m._scene.isStarted=()=>true; expect(2);
m._nextScene={}; expect(1);
'''], check=True)

    @unittest.skipUnless(os.getenv('QT_QPA_PLATFORM') == 'offscreen', 'Qt offscreen only')
    def test_ui(self):
        try:
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest('Qt unavailable')
        from rpgrimoire import library
        from rpgrimoire.gui_qt import Window
        from rpgrimoire.ui.settings import Settings, Properties
        from rpgrimoire.ui.palette import Palette
        app = QApplication.instance() or QApplication([])
        with patch.object(config, 'PROBLEMS', []), patch.object(library, 'load_index', return_value=[]):
            w = Window(config.validate({}))
        s = Settings(w)
        s.search.setText('cheats')
        s.editors['cheats','enable_cheats'].click()
        self.assertTrue(s.draft['cheats']['enable_cheats'])
        self.assertFalse(w.cfg['cheats']['enable_cheats'])
        p = Properties(w, library.Game('a','/tmp/a','Test','rmxp'))
        self.assertEqual(len(p.cheat_fields), len(cheats.DEFAULTS) - 1)
        menu = Palette(w)
        menu.search.setText('cheat')
        self.assertEqual(menu.items.count(), 2)
        app.processEvents()
        w.close()
