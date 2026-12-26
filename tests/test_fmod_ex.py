import tests  # noqa: F401  puts src/ on the path
import shutil
import subprocess
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
class FmodEx(unittest.TestCase):
    def test_preload(self):
        root = Path(__file__).resolve().parents[1]
        subprocess.run(['ruby', '-'], cwd=root, check=True, text=True, input=r'''
module Audio
  def self.bgm_play(*args); args.last; end
  def self.bgs_play(*args); args.last; end
  def self.bgm_pos; 12; end
  def self.bgs_pos; 3.5; end
end
ENV['RPGRIMOIRE_FMOD_FALLBACK'] = '1'
ENV['RPGRIMOIRE_ZEUS'] = '0'
load 'src/rpgrimoire/vxace_compat.rb'

def sample
  pack = Array.new(152) { |i| [i, '', nil, ''] }
  pack[0] = [0, 'RGSS Linker', nil, <<~SRC]
    Win32API.new('RGSS Linker.dll', 'RGSSLinker_Initialize')
    module Kernel
      def load_module; GetPrivateProfileString; end
    end
  SRC
  pack[1] = [1, 'Audio (Fmodex)', nil, <<~SRC]
    Kernel.load_module 'RGSS FmodEx.dll','Init_FmodEx'
    FmodEx.init(32)
    module Audio
      def self.bgm_play; end
    end
  SRC
  pack[2] = [2, 'FMOD Ex Audio', nil, <<~SRC]
    # class Scene_Battle
    =begin
    module Other
    File.open('test')
    =end
    module FModEx
      class DLL; end
      Win32API.new('kernel32', 'LoadLibrary').call('fmodex.dll')
      Win32API.new('fmodex.dll', 'FMOD_System_Create')
    end
    module FMod; end
    module Audio
      def self.bgm_play; end
    end
    Thread.new { Audio.update }
  SRC
  pack[101] = [101, 'bgm_main', nil, 'class Game_System; def pos; FMod::bgm_position; end; end']
  pack[102] = [102, 'bgm_extras', nil, 'class Scene_Map; def pos; FMod.bgs_position; end; end']
  pack
end

def unchanged(pack)
  before = Marshal.dump(pack)
  RPGrimoireCompat.inspect_pack(pack)
  raise 'partial removal' unless Marshal.dump(pack) == before
end

['auto', '0,1,2'].each do |mode|
  ENV['RPGRIMOIRE_LINKER'] = mode
  pack = sample
  before = Marshal.dump(pack.drop(3))
  RPGrimoireCompat.inspect_pack(pack)
  raise unless pack[0][3].empty? && pack[1][3].empty?
  raise unless pack[2][3] == RPGrimoireCompat::FMOD_POSITIONS
  raise unless before == Marshal.dump(pack.drop(3))
  eval(pack[2][3])
  raise unless FMod::bgm_position.eql?(12.0) && FMod.bgs_position.eql?(3.5)
  raise unless Audio.bgm_play('x', 80, 100, FMod.bgm_position) == 12.0
  raise unless Audio.bgs_play('x', 80, 100, FMod::bgs_position) == 3.5
  pack = sample.take(3)
  pack << [3, '', nil, "x = 1 # FMod.bgs_position\n# FMod.bgm_position\n=begin\nFMod\n=end\n"]
  RPGrimoireCompat.inspect_pack(pack)
  raise unless pack[2][3].empty?
  ['class Foo', 'class Scene_Test', 'class Game_System', 'module Other', 'DataManager',
   'rgss_main', '$scene = nil', 'require "x"', 'eval(x)', 'File.open(x)',
   'File.write(x)', 'File.delete(x)', 'module Audio::Other'].each do |bad|
    pack = sample
    pack[2][3] << bad
    unchanged(pack)
  end
  pack = sample
  pack[2][3].sub!('FMOD_System_Create', 'Other')
  unchanged(pack)
  pack = sample
  pack[120][3] = 'FModEx.init(16)'
  unchanged(pack)
end
module Audio
  def self.bgm_pos; raise 'missing'; end
  def self.bgs_pos; raise 'missing'; end
end
raise unless FMod.bgm_position.eql?(0.0) && FMod.bgs_position.eql?(0.0)
['off', '0,1'].each do |mode|
  ENV['RPGRIMOIRE_LINKER'] = mode
  unchanged(sample)
end
ENV['RPGRIMOIRE_LINKER'] = 'auto'
pack = sample.take(2)
RPGrimoireCompat.inspect_pack(pack)
raise unless pack.all? { |row| row[3].empty? }
pack = sample.drop(2)
RPGrimoireCompat.inspect_pack(pack)
raise unless pack.first[3] == RPGrimoireCompat::FMOD_POSITIONS
pack = [[0, 'FMOD Ex Library', nil, sample[2][3].split('module Audio').first],
        [1, 'FMOD Ex Audio', nil, 'module Audio; def self.bgm_play; FMod.play; end; end']]
RPGrimoireCompat.inspect_pack(pack)
raise unless pack.all? { |row| row[3].empty? }
ENV['RPGRIMOIRE_FMOD_FALLBACK'] = '0'
unchanged(sample)
''')
