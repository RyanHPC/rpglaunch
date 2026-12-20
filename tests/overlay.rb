require 'json'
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
    def gets; s = chunk; self.chunk = ''; s; end
    def scroll_v; y = wheel; self.wheel = 0; y; end
  end
end
Color = Struct.new(:r,:g,:b)
class Sprite
  attr_accessor :z,:x,:bitmap,:visible
  def disposed?; false; end
end
class Bitmap
  attr_accessor :size,:color,:name
  def initialize(*); clear; end
  def font; self; end
  def clear; $paint = []; end
  def draw_text(x,y,w,h,msg,align); $paint << ['t',x,y,w,h,msg,align,size,color.to_a]; end
  def fill_rect(x,y,w,h,c); $paint << ['b',x,y,w,h,c.to_a]; end
end
class Party
  attr_accessor :members,:gold,:item
  def gain_gold(n); self.gold += n; end
  def gain_item(obj,n); self.item = [obj.id,n]; end
end
$game_party = Party.new
$game_party.gold = 1250
hero = Struct.new(:name,:level,:maxhp).new('勇者',12,200)
$game_party.members = [hero]
Item = Struct.new(:id,:name)
$data_items = [nil] + (1..80).map { |i| Item.new(i,"Potion #{i}") }
$data_system = Struct.new(:switches,:variables).new([nil,'Door'],[nil,'Count'])
$game_switches, $game_variables = [nil,false], [nil,8]
ENV['RPGL_SPEED'] = 'v1:F7:F8:4x:1:F6:F10:0:toolbar:2:0:pt-BR'
require_relative '../rpglaunch/speed'
def tap(*keys)
  keys.each do |key|
    $key = key
    Graphics.update
    $key = nil
    Graphics.update
  end
end
ui = RPGLaunchSpeed
raise unless RPGLaunchNav.interval(2) < RPGLaunchNav.interval(0)
raise unless RPGLaunchNav.advance(0,15,50,5).between?(1,319)
tap(nil)
raise if $paint
tap(:F10)
puts JSON.generate($paint) if ENV['CAPTURE']
raise unless ui.safe(hero.name) == 'U+52C7U+8005'
tap(:DOWN,:LEFT,:S,:RIGHT)
raise unless hero.level == 21
raise unless ui.uses_key?(:F6) && !ui.uses_key?(:F11)
tap(:DOWN,:D)
Input.chunk = '1234'
tap(:RETURN,:RIGHT)
raise unless $game_party.gold == 2484 && !Input.text_input
tap(:DOWN,:RETURN,:RETURN,:END)
Input.wheel = 1
tap(nil,:RETURN)
raise unless $game_party.item == [79,10]
tap(:F)
Input.chunk = 'potion 62'
tap(:RETURN,:RETURN)
raise unless $game_party.item == [62,10]
ui.go(:stats)
tap(:LEFT)
raise unless hero.maxhp == 190
ui.go(:switches)
tap(:RETURN)
raise unless $game_switches[1]
ui.go(:variables)
tap(:LEFT)
raise unless $game_variables[1] == -2
