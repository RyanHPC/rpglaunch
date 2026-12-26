"""Regression tests for the injected speed/cheat scripts (speed.rb, speed.js,
native_windows.rb). They drive the real scripts with mocks of the RGSS and
RPG Maker MV/MZ APIs: no game, mkxp-z or NW.js is involved."""
import tests  # noqa: F401  puts src/ on the path
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Mock RGSS runtime shared by the Ruby cases. Window classes are opt-in so the
# generic (sprite drawn) fallback and the native window path can both be reached.
PRELUDE = r'''
ROOT = ENV.fetch('RPGRIMOIRE_ROOT')
def check(cond, msg); raise msg unless cond; end
module Graphics
  def self.width; 544; end
  def self.height; 416; end
  def self.update; end
  def self.frame_rate; 60; end
  def self.frame_rate=(_); end
end
module Input
  class << self
    attr_accessor :text_input, :chunk, :wheel
    def pressex?(k); k == $key; end
    def gets; ''; end
    def scroll_v; 0; end
    if ENV['MODAL'] == '1'
      def update; $on_update.call; end
    end
  end
end
Color = Struct.new(:r,:g,:b,:a)
class Sprite
  attr_accessor :z,:x,:bitmap,:visible
  def disposed?; false; end
end
class Bitmap
  attr_accessor :size,:color,:name
  def initialize(*); clear; end
  def font; self; end
  def clear; $paint = []; end
  def draw_text(x,y,w,h,msg,align); $paint << ['t',x,y,w,h,msg,align]; end
  def fill_rect(x,y,w,h,c); $paint << ['b',x,y,w,h]; end
end
class Party
  attr_accessor :members,:gold,:item
  def gain_gold(n); self.gold += n; end
  def gain_item(obj,n); self.item = [obj.id,n]; end
  def item_number(obj); item && item.first == obj.id ? item.last : 0; end
  def max_item_number(obj); 17; end
end
Item = Struct.new(:id,:name)
Hero = Struct.new(:name,:level)
def new_party(hero_name = 'Hero')
  party = Party.new
  party.gold = 1250
  party.members = [Hero.new(hero_name,12)]
  party
end
$game_party = new_party
$data_items = [nil] + (1..3).map { |i| Item.new(i,"Potion #{i}") }
$data_system = Struct.new(:switches,:variables).new([nil,'Door'],[nil,'Text','Count'])
$game_switches, $game_variables = [nil,false], [nil,'abc',8]
if ENV['WINDOWS']
  $windows = []
  class Window_Selectable
    attr_writer :contents
    attr_accessor :index,:z,:visible,:width,:height,:y,:openness
    def initialize(*); @height = 120; $windows << self; end
    def disposed?; @disposed; end
    def dispose; @disposed = true; end
    def create_contents; end
    def contents; self; end
    def item_rect(i); Struct.new(:x,:y,:width,:height).new(0,i*24,220,24); end
    def draw_item_name(*); raise 'game script bug' if $break == :list; end
    def draw_text(*); end
    def refresh; end
  end
  class Window_Command < Window_Selectable
    if ENV['WINDOWS'] == '3'
      def initialize(x,y); super; make_command_list; end
      def add_command(label,key); (@commands ||= []) << label; end
    else
      def initialize(width,labels); super; @commands = labels; end
    end
  end
  if ENV['WINDOWS'] == '3'
    class Window_ItemList < Window_Selectable
      def refresh; make_item_list; raise 'game script bug' if $break == :list; end
    end
  end
  class Window_Message < Window_Selectable
    def draw_text_ex(x,y,s); raise 'game script bug' if $break == :message; end
  end
  class Window_ShopNumber < Window_Selectable
    def set(item,limit,price); raise 'game script bug' if $break == :shop; end
  end
end
# Scroll mode off: two quick taps on the same key would start auto-scroll.
ENV['RPGRIMOIRE_SPEED'] = 'v1:F7:F8:4x:1:F6:F10:0:toolbar:2:0:pt-BR:off:100:0'
require File.expand_path('src/rpgrimoire/speed', ROOT)
def tap(*keys)
  keys.each do |key|
    $key = key
    Graphics.update
    $key = nil
    Graphics.update
  end
end
def disabled?; RPGrimoireSpeed.instance_variable_get(:@disabled); end
def ivar(name); RPGrimoireSpeed.instance_variable_get(name); end
def texts; $paint.select { |p| p[0] == 't' }.map { |p| p[5] }; end
'''

# Bug 1: names that are not valid UTF-8.
NON_UTF8_HERO = r'''
sjis = "勇者".encode('Shift_JIS')
binary = "\xE5\x8B\x87\xE8\x80\x85".b
[sjis, binary].each do |name|
  $game_party = new_party(name)
  tap(:F10, :RETURN, :RETURN)
  check(!disabled?, "level up with a #{name.encoding} hero name disabled the tool")
  check($game_party.members.first.level == 13, 'level up was not applied')
  check(ivar(:@message) == 'Player is Level 13 now.', "unexpected message #{ivar(:@message).inspect}")
  tap(:RETURN, :ESCAPE)
end
puts 'ok'
'''

NON_UTF8_ITEM = r'''
# The amount page joins the item name with a non-ASCII separator.
bin_name = "\x83|\x81[\x83V\x83\x87\x83\x93".b
$data_items = [nil, Item.new(1,bin_name)]
$game_party = new_party
tap(:F10, :DOWN, :DOWN, :RETURN)
tap(:RETURN)
check(!disabled?, 'opening the amount page for a non-UTF-8 item name disabled the tool')
check(ivar(:@page) == :number, "expected the amount page, got #{ivar(:@page).inspect}")
check(texts.any? { |t| t.b.include?(bin_name) }, 'the item name was not drawn on the amount page')
tap(:RETURN)
check(!disabled?, 'obtaining a non-UTF-8 item disabled the tool')
check($game_party.item == [1,1], "item was not granted: #{$game_party.item.inspect}")
check(ivar(:@message).b.include?(bin_name), 'obtained message lost the item name')
puts 'ok'
'''

# Bug 2: cheat actions with no game loaded.
NO_GAME_LEVEL = r'''
$game_party = nil
tap(:F10, :RETURN, :RETURN)              # Level Up > 1 Level
check(!disabled?, 'Level Up without a party disabled the tool')
$game_party = new_party
tap(:ESCAPE, :DOWN, :RETURN, :RETURN)    # Gain Gold > 100 G
check(!disabled?, 'the tool was disabled')
check($game_party.gold == 1350, "gold was not granted after loading: #{$game_party.gold}")
puts 'ok'
'''

NO_GAME_GOLD = r'''
$game_party = nil
tap(:F10, :DOWN, :RETURN, :RETURN)       # Gain Gold > 100 G
check(!disabled?, 'Gain Gold without a party disabled the tool')
$game_party = new_party
tap(:RETURN)
check(!disabled?, 'the tool was disabled')
check($game_party.gold == 1350, "gold was not granted after loading: #{$game_party.gold}")
puts 'ok'
'''

NO_GAME_ITEMS = r'''
$game_party = nil
tap(:F10, :DOWN, :DOWN, :RETURN)         # Get Items list
check(!disabled?, 'opening Get Items without a party disabled the tool')
check(ivar(:@page) == :items, "expected the items page, got #{ivar(:@page).inspect}")
tap(:RETURN)                             # pick the first item
check(!disabled?, 'picking an item without a party disabled the tool')
check(ivar(:@page) == :items, 'an item was accepted without a party')
# The tool must still work once a game is loaded.
$game_party = new_party
tap(:RETURN, :RETURN)
check(!disabled?, 'the tool was disabled')
check($game_party.item == [1,1], "item was not granted after loading: #{$game_party.item.inspect}")
puts 'ok'
'''

# Bug 3: a variable holding text.
TEXT_VARIABLE = r'''
tap(:F6, :LEFT, :RETURN, :END, :UP, :RETURN)   # Settings > Variables
check(ivar(:@page) == :variables, "expected the variables page, got #{ivar(:@page).inspect}")
tap(:RETURN)
check(!disabled?, 'Enter on a text variable disabled the tool')
tap(:RIGHT, :LEFT)
check(!disabled?, 'Left/Right on a text variable disabled the tool')
check($game_variables[1] == 'abc', "text variable was changed: #{$game_variables[1].inspect}")
tap(:DOWN, :RETURN, :RIGHT, :RIGHT, :LEFT)
check($game_variables[2] == 10, "numeric variable should still change: #{$game_variables[2].inspect}")
puts 'ok'
'''

# Bug 4: the Reset icon.
RESET = r'''
class RGSSReset < Exception; end
$queue = [nil, :RIGHT, nil, :RETURN]
$on_update = lambda do
  raise 'modal loop never ended' if $queue.empty?
  $key = $queue.shift
end
$key = :F6
begin
  Graphics.update
  raise 'RGSSReset was not raised'
rescue RGSSReset
end
$key = nil
check(!RPGrimoireSpeed.modal?, 'the toolbar is still modal after Reset')
Graphics.update   # must return instead of waiting for F6/Esc
puts 'ok'
'''

# Bug 5: windows that fail after being created.
HALF_BUILT = r'''
def leaks; $windows.reject(&:disposed?); end
stage = ENV.fetch('STAGE')
$break = :list if stage == 'list'
tap(:F10, :DOWN, :DOWN, :RETURN)
if stage == 'list'
  tap(:DOWN, :DOWN, :UP)   # every repaint that rebuilds the window used to leak one
  check(!disabled?, 'a failing item window disabled the tool')
  check(leaks.empty?, "#{leaks.size} half-built item window(s) left on screen")
else
  tap(:RETURN)
  check(ivar(:@page) == :number, 'expected the amount page')
  if stage == 'shop'
    $break = :shop
    tap(:ESCAPE, :RETURN, :RIGHT, :LEFT)
    check(ivar(:@page) == :number, 'expected the amount page again')
    check(!disabled?, 'a failing amount window disabled the tool')
    check(leaks.empty?, "#{leaks.size} half-built amount window(s) left on screen")
  else
    $break = :message
    tap(:RETURN)
    check(ivar(:@page) == :message, "expected the message page, got #{ivar(:@page).inspect}")
    check(!disabled?, 'a failing message window disabled the tool')
    check(leaks.empty?, "#{leaks.size} half-built message window(s) left on screen")
  end
end
puts 'ok'
'''

NODE_HARNESS = r'''
const fs = require('fs'), vm = require('vm'), assert = require('assert');
const script = fs.readFileSync(process.env.RPGRIMOIRE_ROOT + '/src/rpgrimoire/speed.js', 'utf8');
const h = {};
function el() { return {children: [], style: {}, appendChild(n) { this.children.push(n); }}; }
const document = {createElement: el, body: el()};
let vars = [null, 'abc', 8];
const window = {
  $gameVariables: {value(i) { return vars[i]; }, setValue(i, v) { vars[i] = v; }},
  $gameSwitches: {value() { return false; }, setValue() {}},
  $dataSystem: {switches: [null], variables: [null, 'Text', 'Count']},
  Input: {}, innerWidth: 816, innerHeight: 624,
  addEventListener(k, f) { h[k] = f; },
  SceneManager: {updateScene() {}},
};
vm.runInNewContext(script + "('v1:F7:F8:4x:1')", {window, document, process, setTimeout() {}, clearTimeout() {}});
h.load();
function tap(...keys) {
  for (const key of keys) for (const type of ['keydown', 'keyup'])
    h[type]({key, type, preventDefault() {}, stopImmediatePropagation() {}});
}
tap('F6', 'ArrowLeft', 'Enter', 'End', 'ArrowUp', 'Enter');   // Settings > Variables
tap('Enter', 'ArrowRight', 'ArrowLeft', 'ArrowRight');
assert.strictEqual(vars[1], 'abc', 'text variable became ' + String(vars[1]));
tap('ArrowDown', 'Enter', 'ArrowRight', 'ArrowRight', 'ArrowLeft');
assert.strictEqual(vars[2], 10);
console.log('ok');
'''


def run_ruby(source, **env):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'case.rb'
        # Written as a file: Ruby reads it as UTF-8 whatever the locale is.
        path.write_text(PRELUDE + source, encoding='utf-8')
        return subprocess.run(['ruby', str(path)], cwd=ROOT, timeout=30, capture_output=True,
                              env={**os.environ, 'RPGRIMOIRE_ROOT': str(ROOT), **env})


@unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
class RubyCases(unittest.TestCase):
    def run_case(self, source, **env):
        done = run_ruby(source, **env)
        err = done.stderr.decode('utf-8', 'replace')
        self.assertEqual(done.returncode, 0, err)
        self.assertEqual(done.stdout.decode().strip(), 'ok', err)

    def test_non_utf8_hero_name_does_not_disable_the_tool(self):
        self.run_case(NON_UTF8_HERO)

    def test_non_utf8_item_name_does_not_disable_the_tool(self):
        self.run_case(NON_UTF8_ITEM)

    def test_level_up_without_a_game(self):
        self.run_case(NO_GAME_LEVEL)

    def test_gold_without_a_game(self):
        self.run_case(NO_GAME_GOLD)

    def test_items_without_a_game(self):
        self.run_case(NO_GAME_ITEMS)

    def test_items_without_a_game_with_native_windows(self):
        self.run_case(NO_GAME_ITEMS, WINDOWS='3')

    def test_text_variable_is_left_alone(self):
        self.run_case(TEXT_VARIABLE)

    def test_reset_icon_closes_the_toolbar(self):
        self.run_case(RESET, MODAL='1')

    def test_failed_item_list_window_is_disposed(self):
        for version in ('2', '3'):
            with self.subTest(rgss=version):
                self.run_case(HALF_BUILT, WINDOWS=version, STAGE='list')

    def test_failed_amount_window_is_disposed(self):
        for version in ('2', '3'):
            with self.subTest(rgss=version):
                self.run_case(HALF_BUILT, WINDOWS=version, STAGE='shop')

    def test_failed_message_window_is_disposed(self):
        for version in ('2', '3'):
            with self.subTest(rgss=version):
                self.run_case(HALF_BUILT, WINDOWS=version, STAGE='message')


@unittest.skipUnless(shutil.which('node'), 'requires node')
class NodeCases(unittest.TestCase):
    def test_text_variable_is_left_alone(self):
        done = subprocess.run(['node', '-e', NODE_HARNESS], cwd=ROOT, timeout=30, capture_output=True,
                              env={**os.environ, 'RPGRIMOIRE_ROOT': str(ROOT)})
        self.assertEqual(done.returncode, 0, done.stderr.decode('utf-8', 'replace'))


if __name__ == '__main__':
    unittest.main()
