import tests  # noqa: F401  puts src/ on the path
import os
from pathlib import Path
import shutil
import subprocess
import unittest
from rpgrimoire import cheats, config, profiles

ROOT = Path(__file__).resolve().parents[1]


class Tools(unittest.TestCase):
    def test_options(self):
        cfg = config.validate({'cheats': {'enable_cheats': True, 'cycle_speed': 'F10'},
                               'profiles': {'g': {'cheats': {'toolbar_visible': True,
                                            'speed_indicator': 'off', 'toast_seconds': 7}}}})
        self.assertEqual(cheats.contract(profiles.apply(cfg, 'g')), 'v1:F10:F8:4x:1:F6:F9:1:off:7')
        for bad in ({'menu_key':'F7'}, {'toast_seconds':0}, {'speed_indicator':'always'}):
            with self.assertRaises(ValueError):
                config.validate({'cheats':bad})

    @unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
    def test_stride_and_menu(self):
        for base in (40,60):
            for rate in (1,2,3,4):
                subprocess.run(['ruby','-e', '''
module Graphics
  class << self
    attr_accessor :frame_count, :frame_rate, :renders
    def width; 544; end
    def update; self.renders += 1; self.frame_count += 1; end
  end
end
module Input
  def self.pressex?(k); $keys.include?(k); end
end
class Sprite
  attr_accessor :bitmap,:x,:z,:visible,:contents
  def initialize(*args); end
  def disposed?; false; end
  def dispose; end
end
Window_Base = Sprite
Color = Sprite
class Bitmap < Sprite
  attr_accessor :size
  def font; self; end
  def clear; end
  def draw_text(*args); end
  def fill_rect(*args); end
end
class Party
  attr_reader :gold
  def members; [Struct.new(:name).new('Test')]; end
  def gain_gold(n); @gold = n; end
end
$game_party = Party.new
Graphics.renders = Graphics.frame_count = 0
Graphics.frame_rate = base = ARGV[0].to_i
rate = ARGV[1].to_i
$keys = rate == 1 ? [] : [:F8]
ENV['RPGRIMOIRE_SPEED'] = "v1:F7:F8:#{[2,rate].max}x:1"
require_relative 'src/rpgrimoire/speed'
(base*rate).times { Graphics.update }
raise unless Graphics.renders == base && Graphics.frame_count == base*rate && Graphics.frame_rate == base
[:F10,nil,:DOWN,nil,:RETURN,nil,:DOWN,nil,:RETURN,nil,:F6].each { |k| $keys = [k]; Graphics.update }
raise unless $game_party.gold == 1000
$game_player = Struct.new(:through).new(false)
[:F10,nil,:NUMBER_6].each do |k|
  $keys = [k]; Graphics.update
end
raise unless $game_player.through
''', str(base), str(rate)], cwd=ROOT, check=True)

    @unittest.skipUnless(shutil.which('node'), 'requires node')
    def test_nw_recovery(self):
        js = (ROOT / 'src/rpgrimoire/speed.js').read_text()
        subprocess.run(['node','-e', '''
let count=0, h={};
const window={Input:{},addEventListener(k,f){h[k]=f},SceneManager:{
 _scene:{},_sceneStarted:true,updateScene(){if(++count===2) throw Error('test')},updateInputData(){}}};
''' + js + '''('v1:F7:F8:4x:0');
h.load(); h.keydown({key:'F8',type:'keydown',preventDefault(){},stopImmediatePropagation(){}});
window.SceneManager.updateScene(); window.SceneManager.updateScene();
require('assert').equal(count,3);
'''], check=True)
