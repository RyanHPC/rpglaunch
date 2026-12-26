import tests  # noqa: F401  puts src/ on the path
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave
import zlib

from rpgrimoire import profiles, script_pack, trackers, runners


def num(n):
    return bytes([n+5]) if 0 < n < 123 else b'\x02' + n.to_bytes(2, 'little')


def string(s):
    return b'"' + num(len(s)) + s


class Compatibility(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.pack = self.folder / 'Scripts.rxdata'

    def read(self, data):
        self.pack.write_bytes(b'\x04\x08' + data)
        return list(script_pack.sections(self.pack))

    def test_18_and_bignum(self):
        for ext in ('rxdata', 'rvdata', 'rvdata2'):
            self.pack = self.pack.with_suffix('.'+ext)
            data = b'[\x06[\x08l+\x07\xff\xff\xff\x7f' + string('音楽'.encode('cp932')) + string(zlib.compress(b'raise'))
            self.assertEqual(self.read(data), [(0, '音楽', 'raise')])

    def test_encoding_and_links(self):
        # root 0, first row 1, title 2, compressed source 3
        a = b'[\x08i\x06I'+string(b'Audio')+b'\x06:\x06ET'+string(zlib.compress(b'bgm'))
        b = b'[\x08i\x07I'+string(b'SE')+b'\x06;\0F@\x08'
        c = b'[\x08i\x08@\x07@\x08'
        self.assertEqual(self.read(b'[\x08'+a+b+c), [(0,'Audio','bgm'),(1,'SE','bgm'),(2,'Audio','bgm')])

    def test_named_encoding(self):
        data = b'[\x06[\x08i\0I'+string(b'XP')+b'\x06:\x0dencoding'+string(b'Windows-31J')+string(zlib.compress(b''))
        self.assertEqual(self.read(data), [(0,'XP','')])

    def test_invalid(self):
        for data in (b'@\0', b';\0', b'o', b'[\xff', b'I'*30, b'[\x06@\0', b'"\x07a'):
            with self.assertRaises(ValueError):
                self.read(data)

    def test_zlib_limits(self):
        for packed in (zlib.compress(b'a'*4200000), zlib.compress(b'a')[:-1]):
            with self.assertRaisesRegex(ValueError, 'zlib'):
                self.read(b'[\x06[\x08i\0'+string(b'A')+string(packed))

    def test_isolated(self):
        cfg = {'mkxp': {'linker':'auto'}, 'profiles': {'a': {'mkxp': {'linker':[0,2]}}}}
        self.assertEqual(profiles.apply(cfg, 'a')['mkxp']['linker'], [0,2])
        self.assertEqual(profiles.apply(cfg, 'b')['mkxp']['linker'], 'auto')

    def test_cache(self):
        src = self.folder/'intro.it'
        src.write_bytes(b'original')
        def fake(args, timeout):
            with wave.open(args[-1], 'wb') as w:
                w.setparams((2,2,44100,0,'NONE','not compressed'))
                w.writeframes(bytes(4096))
            return SimpleNamespace(returncode=0)
        with patch.object(trackers.movies, '_run', side_effect=fake) as run, patch.object(shutil,'disk_usage',return_value=SimpleNamespace(free=10**9)):
            a = trackers.render(src,self.folder,'key',{'ffmpeg':'ffmpeg'},print)
            self.assertTrue(a.is_file())
            self.assertEqual(a, trackers.render(src,self.folder,'key',{},print))
            run.assert_called_once()
        self.assertEqual(src.read_bytes(), b'original')

    @unittest.skipUnless(shutil.which('ruby'), 'ruby')
    def test_pair(self):
        script = r'''
module Audio
  def self.bgm_play; :native; end
end
module Input
  def self.mouse_x; 12; end
  def self.mouse_y; 13; end
end
l = <<~L
module Kernel
 @x = Win32API.new('RGSS Linker.dll','RGSSLinker_Initialize','p','i')
 Win32API.new('kernel32','GetPrivateProfileString')
 def load_module(a,b); end
end
L
a = <<~A
module Audio
 Kernel.load_module('RGSS FmodEx.dll','Init_FmodEx')
 ::FmodEx.init(32)
 def self.bgm_play; end
end
A
def pack(l,a)
 [[1,'RGSS Linker',nil,l],[2,'Audio',nil,a],[3,'Main',nil,'game']]
end
$RGSS_SCRIPTS = pack(l,a)
load ARGV.first
raise unless $RGSS_SCRIPTS.map(&:last) == ['', '', 'game'] && Audio.bgm_play == :native
mixed = pack(l,a+"\nclass Game_Map; end")
RPGrimoireCompat.linker(mixed)
raise unless mixed[0][3] == l
ENV['RPGRIMOIRE_LINKER'] = '0,1'
other = pack(l,a.sub('32','16'))
RPGrimoireCompat.linker(other)
raise unless other[1][3].empty?
raise unless Win32API.new('optional.dll','ping').Call == 7
buf = ' '*8
Win32API.new('user32','GetCursorPos').call(buf)
raise unless buf.unpack('l<2') == [12,13]
begin
 Win32API.new('kernel32','ReadProcessMemory')
 raise 'accepted'
rescue RuntimeError => e
 raise unless e.message.include?('readprocessmemory')
end
'''
        env = dict(os.environ, RPGRIMOIRE_FMOD_FALLBACK='1', RPGRIMOIRE_LINKER='auto', RPGRIMOIRE_MOUSE='client', RPGRIMOIRE_RULES='optional!ping=7')
        subprocess.run(['ruby','-e',script,str(Path(runners.__file__).with_name('vxace_compat.rb'))],env=env,check=True,timeout=10)
