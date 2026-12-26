import tests  # noqa: F401  puts src/ on the path
import shutil
import subprocess
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
class LoopTable(unittest.TestCase):
    def run_ruby(self, body):
        code = r'''
module Audio
  def self.bgm_play(*args); args; end
end
ENV['RPGRIMOIRE_FMOD_FALLBACK'] = '1'
ENV['RPGRIMOIRE_LINKER'] = 'auto'
load 'src/rpgrimoire/vxace_compat.rb'
def pack
  [[0, 'RGSS Linker', nil, <<~'LINK'], [1, 'Audio (Fmodex)', nil, <<~'AUDIO']]
    Win32API.new('RGSS Linker.dll','RGSSLinker_Initialize')
    module Kernel
      def load_module; GetPrivateProfileString; end
    end
  LINK
    Kernel.load_module 'RGSS FmodEx.dll','Init_FmodEx'
    FmodEx.init(32)
    module Audio
      # LOOP_TABLE = {'hidden'=>[0,0]}
      LOOP_TABLE = {
        'titlescreen_LN' => [7997, -1], # unknown unit
        "FFRE_Extended"=>[24504,152502],
      }
      LOOP_TABLE.each do |i| i[0].downcase! end
      def self.bgm_play; end
    end
  AUDIO
end
''' + body
        result = subprocess.run(['ruby', '-'], input=code, text=True, capture_output=True,
                                cwd=Path(__file__).resolve().parents[1])
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stderr

    def test_linked(self):
        log = self.run_ruby('''
2.times do
  rows = pack
  RPGrimoireCompat.inspect_pack(rows)
  raise unless rows.all? { |row| row[3].empty? }
end
raise unless Audio.bgm_play('song',80,100,3.5) == ['song',80,100,3.5]
''')
        self.assertEqual(log.count('LOOP_TABLE'), 1)
        self.assertIn('#1 LOOP_TABLE', log)
        self.assertIn('"titlescreen_LN"=[7997,-1]', log)
        self.assertIn('"FFRE_Extended"=[24504,152502]', log)
        self.assertNotIn('hidden', log)

    def test_refusal(self):
        log = self.run_ruby('''
rows = pack
rows.last[3] << "class Game_Player; end"
RPGrimoireCompat.inspect_pack(rows)
raise if rows.last[3].empty?
ENV['RPGRIMOIRE_LINKER'] = 'off'
RPGrimoireCompat.inspect_pack(pack)
''')
        self.assertNotIn('LOOP_TABLE', log)

    def test_standalone_dynamic(self):
        log = self.run_ruby('''
rows = [[0,'FMOD',nil,"Win32API LoadLibrary fmodex.dll System_Create"],
        [1,'FMOD Audio',nil,<<~'SRC']]
module Audio
  LOOP_TABLE = {"x"=>[1,2], "y"=>[raise,3]}
  def self.bgm_play; FMod; end
end
SRC
RPGrimoireCompat.inspect_pack(rows)
raise unless rows.last[3].empty?
''')
        self.assertIn('unrecognized expression', log)
        self.assertNotIn('"x"=', log)
