module Input
  def self.pressex?(key); $keys.include?(key); end
  def self.trigger?(key); key == :F5; end
  def self.press?(_); false; end
  def self.mouse_x; 11; end
  def self.mouse_y; 17; end
  def self.update; $polls += 1; $keys = $polls == 1 ? [] : [:F6]; end
end
module Graphics
  def self.frame_rate; 60; end
  def self.frame_rate=(_); end
  def self.update; $renders += 1; :ok; end
end
class Win32API; end
ENV['RPGRIMOIRE_SPEED'] = 'v1:F7:F8:4x:0'
ENV['RPGRIMOIRE_MOUSE'] = 'client'
$polls = $renders = $aliases = 0
$keys = [:F10, 65]
require_relative '../src/rpgrimoire/vxace_compat'
require_relative '../src/rpgrimoire/speed'
$api = Win32API.new('user32', 'GetAsyncKeyState')
module Input
  def self.pressex?(k); $api.call(k) != 0; end
  def self.trigger?(_); raise 'game trigger'; end
  def self.update; raise 'game update'; end
  def self.press?(_); raise 'game mouse'; end
  def self.mouse_x; raise 'game x'; end
  def self.mouse_y; raise 'game y'; end
end
class << Graphics
  alias game_original update
  def update; $aliases += 1; game_original; end
end
safe = $api
$api = Object.new
def $api.call(k); Input.pressex?(k) ? -32768 : 0; end
begin
  Input.pressex?(65)
  raise 'old shim did not recurse'
rescue SystemStackError
  $api = safe
end
raise unless Input.pressex?(65) && !Input.pressex?(66)
buf = "\0" * 256
raise unless Win32API.new('user32','GetKeyboardState').call(buf) == 1 && buf.getbyte(65) == 128
raise unless Win32API.new('user32','GetCursorPos').call(buf) == 1 && buf.unpack('l<2') == [11,17]
raise unless RPGrimoireInput.read(:trigger?, :F5) && !RPGrimoireInput.read(:press?, 0)
raise unless Graphics.update == :ok && [$aliases, $renders, $polls] == [1, 3, 2]
raise if RPGrimoireSpeed.modal?
