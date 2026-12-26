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
  def draw_text(x,y,w,h,msg,align); $paint << ['t',x,y,w,h,msg,align,size,color.to_a]; end
  def fill_rect(x,y,w,h,c); $paint << ['b',x,y,w,h,c.to_a]; end
end
class Party
  attr_accessor :members,:gold,:item
  def gain_gold(n); self.gold += n; end
  def gain_item(obj,n); self.item = [obj.id,n]; end
  def item_number(obj); item && item.first == obj.id ? item.last : 0; end
  def max_item_number(obj); 17; end
end
$game_party = Party.new
$game_party.gold = 1250
hero = Struct.new(:name,:level,:maxhp).new('勇者',12,200)
$game_party.members = [hero]
Item = Struct.new(:id,:name)
$data_items = [nil] + (1..80).map { |i| Item.new(i,"Potion #{i}") }
$data_system = Struct.new(:switches,:variables).new([nil,'Door'],[nil,'Count'])
$game_switches, $game_variables = [nil,false], [nil,8]
if ENV['RGSS'] == '1'
  class Party
    alias actors members
    undef members
    def item_number(id); raise unless id.is_a?(Integer); item ? item.last : 0; end
    def gain_item(id,n); self.item = [id,n]; end
  end
end
ENV['RPGRIMOIRE_SPEED'] = 'v1:F7:F8:4x:1:F6:F10:0:toolbar:2:0:pt-BR'
require_relative '../src/rpgrimoire/speed'
def tap(*keys)
  keys.each do |key|
    $key = key
    Graphics.update
    $key = nil
    Graphics.update
  end
end
nav = RPGrimoireNav
raise unless nav.interval(2) < nav.interval(0)
raise unless %i[RIGHT LEFT UP DOWN].map { |k| nav.quantity(12,k,99) } == [13,11,22,2]
raise unless nav.quantity(11,:UP,17) == 17 && nav.quantity(1,:DOWN,99) == 1
raise unless nav.move(0,-1,9,true) == 8 && nav.move(8,1,9,true) == 0 && nav.move(8,1,9,false) == 8
r = nav::Repeat.new
r.poll(:DOWN,true,0,true); r.poll(:DOWN,true,0.2,true)
raise unless r.poll(nil,false,0.4,true) == :DOWN
r.poll(:X,true,0.5,true); raise if r.auto
tap(nil); raise if $paint
tap(:F10); raise unless RPGrimoireSpeed.uses_key?(:F6)
puts JSON.generate(RPGrimoireSpeed::MAIN) if ENV['CAPTURE']
tap(:RETURN,:RETURN); raise unless hero.level == 13
tap(:RETURN,:F10,:DOWN,:RETURN,:DOWN,:RETURN); raise unless $game_party.gold == 2250
tap(:RETURN,:F10,:DOWN,:RETURN,:ESCAPE,:DOWN,:RETURN,:END,:RETURN,:UP,:UP,:RETURN)
raise unless $game_party.item == [80,17]

tap(:RETURN,:F10,:DOWN,:RETURN,:END,:UP,:RETURN,:NUMBER_1,:NUMBER_2,:NUMBER_3,:RETURN)
raise unless $game_party.gold == 2373
tap(:RETURN,:F6,:LEFT,:RETURN,:END,:UP,:RETURN,:LEFT)
raise unless $game_variables[1] == 7
tap(:ESCAPE,:UP,:RETURN,:RETURN)
raise unless $game_switches[1]
