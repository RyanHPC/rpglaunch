class Window_Selectable
  attr_writer :contents
  attr_accessor :index,:z,:visible,:width,:height,:y
  def initialize(*); @height = 120; $windows << self; end
  def disposed?; @disposed; end
  def dispose; @disposed = true; end
  def create_contents; end
  def contents; self; end
  def item_rect(i); Struct.new(:x,:y,:width,:height).new(0,i*24,220,24); end
  def draw_item_name(*); end
  def draw_text(*); end
  def refresh; end
end
$windows = []
class Window_Command < Window_Selectable
  if ENV['RGSS'] == '3'
    def initialize(x,y); super; make_command_list; end
    def add_command(label,key); (@commands ||= []) << label; end
  else
    def initialize(width,labels); super; @commands = labels; end
  end
end
if ENV['RGSS'] == '3'
  class Window_ItemList < Window_Selectable
    def refresh; make_item_list; raise unless @data.length == 80 && col_max == 1; end
  end
end
class Window_Message < Window_Selectable
  def draw_text_ex(x,y,s); $notice = s; end
end
class Window_ShopNumber < Window_Selectable
  def set(item,limit,price); raise unless limit == 17; end
end
require_relative 'overlay'
raise unless $windows.any? { |w| w.is_a?(Window_Message) } && $notice == '123 G obtained'
raise unless $windows.any? { |w| w.is_a?(Window_ShopNumber) && w.instance_variable_get(:@number) == 17 }
raise unless $windows.first.instance_variable_get(:@commands) == RPGrimoireSpeed::MAIN
