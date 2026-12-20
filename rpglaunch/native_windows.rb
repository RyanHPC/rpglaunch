# Resolve game classes lazily: the preload runs before Scripts.rvdata2.
module RPGLaunchSpeed
  def command_window(labels,width)
    unless Window_Command.method_defined?(:add_command)
      return Window_Command.new(width,labels)
    end
    klass = Class.new(Window_Command) do
      define_method(:window_width) { width }
      define_method(:make_command_list) { labels.each { |label| add_command(label,:rpgl) } }
    end
    klass.new(0,0)
  end

  def inventory_window(width,height)
    data = @list
    if defined?(Window_ItemList)
      klass = Class.new(Window_ItemList) do
        def col_max; 1; end
        def enable?(_); true; end
        define_method(:make_item_list) { @data = data }
      end
      list = klass.new(0,0,width,height)
      list.refresh
      return list
    end
    list = Window_Selectable.new(0,0,width,height)
    list.instance_variable_set(:@column_max,1)
    list.instance_variable_set(:@item_max,data.length)
    list.create_contents
    data.each_with_index do |item,i|
      rect = list.item_rect(i)
      list.draw_item_name(item,rect.x,rect.y,true)
      list.contents.draw_text(rect.x,rect.y,rect.width,rect.height,owned(item).to_s,2)
    end
    list
  end

  def shop_window(width,height)
    klass = Class.new(Window_ShopNumber) { define_method(:window_width) { width } }
    win = klass.new(0,Graphics.height-height,height)
    win.width = width
    win.create_contents
    win.set(@item,@max,0)
    win
  end

  def message_window
    win = Window_Message.new
    win.y = Graphics.height-win.height
    win.openness = 255 if win.respond_to?(:openness=)
    if win.respond_to?(:draw_text_ex)
      win.draw_text_ex(0,0,@message)
    else
      win.contents.draw_text(0,0,win.contents.width,32,@message,0)
    end
    win
  end

  def render_window
    token = [@page,@list.object_id,@digits.dup]
    if @token != token
      close_native
      return false unless @page
      width = Graphics.width*47/100
      @window = case @page
      when :message then message_window
      when :number then shop_window(width,Graphics.height/3)
      when :custom then command_window([@digits+'|'],width)
      when :items,:weapons,:armors
        @list.first.is_a?(String) ? command_window(@list,width) : inventory_window(width,Graphics.height*2/3)
      else
        command_window(@list,[@list.map(&:size).max*11+32,Graphics.width/4].max)
      end
      @window.z = 95000
      @window.visible = true
      @token = token
    end
    return false unless @window
    if @page == :number
      @window.instance_variable_set(:@number,@amount)
      @window.refresh
    elsif @page != :message
      @window.index = @row
      @window.send(:update_cursor) if @window.respond_to?(:update_cursor,true)
      @window.send(:update_cursor_rect) if @window.respond_to?(:update_cursor_rect,true)
    end
    true
  rescue StandardError => e
    log("generic #{@page}: #{e.message}")
    close_native
    false
  end

  def close_native
    @window.dispose if @window && !@window.disposed?
    @window = @token = nil
  end
end
