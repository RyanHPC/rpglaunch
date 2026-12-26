import tests  # noqa: F401  puts src/ on the path
import shutil
import subprocess
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
class Ruby18Compat(unittest.TestCase):
    def test_array_nitems(self):
        root = Path(__file__).resolve().parents[1]
        subprocess.run(['ruby', '-'], cwd=root, check=True, text=True, input=r'''
module Audio
  def self.bgm_play(*args); end
end
ENV['RPGRIMOIRE_ZEUS'] = '0'
load 'src/rpgrimoire/vxace_compat.rb'
raise 'nitems' unless [].nitems == 0 && [nil, nil].nitems == 0
raise 'nitems' unless [1, nil, false, 2].nitems == 3
class Array; def nitems; :own; end; end
load 'src/rpgrimoire/vxace_compat.rb'
raise 'overrode existing nitems' unless [1].nitems == :own
h = {'a' => 1, 'b' => 2}
raise 'hash index' unless h.index(2) == 'b' && h.index(9).nil?
raise 'array index changed' unless [5, 6].index(6) == 1
''')
