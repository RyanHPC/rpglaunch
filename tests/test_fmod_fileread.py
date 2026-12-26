import tests  # noqa: F401  puts src/ on the path
import shutil
import subprocess
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
class FModFileRead(unittest.TestCase):
    """Hiretsukan FMOD Ex 1.5 (Final Fantasy Friendship): one script, three modules,
    File.open read-only for Looptimes.txt, consumers in Game_System / Scene_Map."""

    def run_ruby(self, body):
        code = r'''
module Audio
  def self.bgm_play(*); end
end
ENV['RPGRIMOIRE_FMOD_FALLBACK'] = '1'
ENV['RPGRIMOIRE_ZEUS'] = '0'
load 'src/rpgrimoire/vxace_compat.rb'
def lib(read)
  <<~SRC
    # Extensions to Game_System and Scene_Battle remember the position
    module FModEx
      class DLL
        FN = 'fmodex.dll'
        def initialize(filename = FN)
          w32_LL = Win32API.new('kernel32.dll', 'LoadLibrary', 'p', 'l')
          @handle = w32_LL.call(filename)
          self.import('System_Create', 'p')
        end
      end
    end
    module FMod
      class SoundFile; attr_accessor :name; end
      def self.times
        if FileTest.exist?("Audio/BGM/Looptimes.txt")
          file = #{read}
          file.close
        end
      end
      def self.rtp
        Win32API.new('advapi32.dll', 'RegOpenKeyExA', 'LPLLP', 'L')
      end
    end
    module Audio
      def self.bgm_play(name, volume, pitch, position = 0)
        FMod::bgm_play(name, volume, pitch, position)
      end
    end
  SRC
end
def pack(read)
  [[0, 'FModEx Library', nil, lib(read)],
   [1, 'Game_System', nil, "class Game_System\n  def pos; @p = FMod::bgm_position; end\nend\n"],
   [2, 'Scene_Map', nil, "class Scene_Map\n  def pos; FMod.bgm_position; end\nend\n"]]
end
'''
        proc = subprocess.run(['ruby', '-e', code + body], capture_output=True, text=True,
                              cwd=Path(__file__).resolve().parents[1], timeout=20)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return proc.stderr

    def test_read_only_open_is_replaced_and_positions_kept(self):
        log = self.run_ruby(r'''
p1 = pack('File.open("Audio/BGM/Looptimes.txt", "r")')
before = p1.drop(1).map { |r| r[3].dup }
RPGrimoireCompat.inspect_pack(p1)
raise 'library kept' if p1[0][3] =~ /LoadLibrary|bgm_play/
raise 'positions shim missing' unless p1[0][3] == RPGrimoireCompat::FMOD_POSITIONS
raise 'consumers changed' unless p1.drop(1).map { |r| r[3] } == before
''')
        self.assertIn('FMOD -> RGSS Audio', log)

    def test_write_modes_and_unknown_modes_are_still_refused(self):
        log = self.run_ruby(r'''
['File.open("x.txt", "w")', 'File.open("x.txt", "a")', 'File.open("x.txt", "r+")',
 'File.open("x.txt")', 'File.open(name, mode)', 'File.write("x.txt", "1")'].each do |read|
  p1 = pack(read)
  before = p1[0][3].dup
  RPGrimoireCompat.inspect_pack(p1)
  raise "replaced: #{read}" unless p1[0][3] == before
end
''')
        self.assertIn('FMOD not replaced: mixed section', log)
