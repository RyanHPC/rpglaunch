import tests  # noqa: F401  puts src/ on the path
import shutil
import subprocess
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
class Buffers(unittest.TestCase):
    def test_outputs(self):
        proc = subprocess.run(['ruby', '-'], cwd=Path(__file__).resolve().parents[1],
                              text=True, capture_output=True, input=r'''
module Input
  def self.pressex?(key); key == 65; end
end
module Graphics
  def self.width; 640; end
  def self.height; 480; end
end
load 'src/rpgrimoire/vxace_compat.rb'
keyboard = Win32API.new('user32', 'GetKeyboardState')
rect = Win32API.new('user32', 'GetClientRect')
raise unless keyboard.call('') == 0 && rect.Call(1, nil) == 0
output = ('a' * 256).freeze
2.times do
  raise unless keyboard.Call(output) == 0 && rect.call(1, output) == 0
end
raise unless output == 'a' * 256
buf = output.dup
raise unless keyboard.call(buf) == 1 && buf.getbyte(65) == 128 && buf.getbyte(66) == 0
raise unless rect.call(1, buf) == 1 && buf.unpack('l<4') == [0, 0, 640, 480]
''')
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for fn in ('getkeyboardstate', 'getclientrect'):
            self.assertEqual(proc.stderr.count(f'{fn}: frozen buffer'), 1)
