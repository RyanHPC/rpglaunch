import shutil
import subprocess
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
class StandaloneAudio(unittest.TestCase):
    def test_layouts(self):
        code = r'''
module Audio
  def self.bgm_play(*); end
end
ENV['RPGL_FMOD_FALLBACK'] = '1'
ENV['RPGL_ZEUS'] = '0'
load 'rpglaunch/vxace_compat.rb'
lib = <<~SRC
  # module Other; end
  module FModEx
  class DLL
    FN='fmodex.dll'
    Sys_C='System_Create'
    def initialize(filename=FN)
      w32_LL = Win32API.new('kernel32.dll','LoadLibrary','p','l')
      @handle = w32_LL.call(filename)
    end
  end
  end
SRC
wrapper = "module Audio\n def self.bgm_play(*a); FModEx.play(*a); end\nend\n"
keep = "class Game_System\n def marker; 42; end\nend\nclass Quest; end\n"
rows = ->(*ss) { ss.each_with_index.map { |s,i| [i, i.zero? ? 'FModEx Library' : 'Som', nil, s.dup] } }
raise unless RPGLaunchCompat.mixed?(lib, true)
[rows.call(lib), rows.call(lib + wrapper + keep), rows.call(lib + keep, wrapper)].each do |pack|
  before = pack.map { |r| r[3].dup }
  pack[0][1] = 'Biblioteca XP' if pack.size > 1
  RPGLaunchCompat.inspect_pack(pack)
  pack.each_with_index do |r,i|
    raise 'DLL ou wrapper restante' if r[3] =~ /LoadLibrary|bgm_play/
    raise 'classe perdida' if before[i].include?(keep) && !r[3].include?(keep)
    raise 'linha alterada' unless before[i].count("\n") == r[3].count("\n")
  end
end
[lib + "class Broken\n", lib + "FModEx.init(32)\n", lib.sub('System_Create','Other')].each do |src|
  pack = rows.call(src)
  RPGLaunchCompat.inspect_pack(pack)
  raise unless pack.first[3] == src
end
ENV['RPGL_FMOD_FALLBACK'] = '0'
pack = rows.call(lib)
RPGLaunchCompat.inspect_pack(pack)
raise unless pack.first[3] == lib
'''
        subprocess.run(['ruby', '-'], input=code, text=True, check=True,
                       cwd=Path(__file__).resolve().parents[1], timeout=20)
