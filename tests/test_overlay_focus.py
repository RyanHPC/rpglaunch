import tests  # noqa: F401  puts src/ on the path
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Focus(unittest.TestCase):
    @unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
    def test_hidden_and_focus(self):
        subprocess.run(['ruby', '-e', '''
module Graphics
  def self.update; :ok; end
  def self.frame_rate; 60; end
  def self.frame_rate=(_); end
end
module Input
  def self.pressex?(k); k == $key; end
  def self.update; raise; end
end
ENV['RPGRIMOIRE_SPEED'] = 'v1:F7:F8:4x:1'
require_relative 'src/rpgrimoire/speed'
[nil,:F6,nil,:INSERT,nil,:DELETE,nil,:F6].zip([false,true,true,false,false,true,true,false]).each do |key,expected|
  $key = key
  RPGrimoireSpeed.tick
  raise unless !!RPGrimoireSpeed.modal? == expected
end
'''], cwd=ROOT, check=True)

    @unittest.skipUnless(shutil.which('node'), 'requires node')
    def test_scene_focus(self):
        subprocess.run(['node', '-e', '''
var h={}, count=0, window={Input:{},addEventListener(k,f){h[k]=f},SceneManager:{updateScene(){count++}}};
''' + (ROOT / 'src/rpgrimoire/speed.js').read_text() + '''('v1:F7:F8:4x:1');
h.load();
function tap(key){
 let blocked=false;
 for (const type of ['keydown','keyup']) h[type]({type,key,preventDefault(){blocked=true},stopImmediatePropagation(){}});
 window.SceneManager.updateScene();return blocked;
}
const assert=require('assert');
assert(!tap('ArrowUp'));tap('F6');assert.equal(count,1);
tap('Insert');assert(!tap('ArrowUp'));assert.equal(count,3);
tap('Delete');assert.equal(count,3);tap('F6');assert.equal(count,4);
'''], check=True)
