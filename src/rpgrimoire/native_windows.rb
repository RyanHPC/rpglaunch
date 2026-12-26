# Resolve game classes lazily: the preload runs before Scripts.rvdata2.
module RPGrimoireSpeed
  def xp?
    $game_party.respond_to?(:actors) && !$game_party.respond_to?(:members)
  end

  def category
    {items: :item,weapons: :weapon,armors: :armor}.fetch(@page == :number ? @parent : @page)
  end

  # No party exists before a game is loaded (title screen); show zero owned.
  def owned(item)
    return 0 unless $game_party
    return $game_party.item_number(item) unless xp?
    $game_party.public_send("#{category}_number",item.id)
  end

  def add(item,n)
    return unless $game_party
    return $game_party.gain_item(item,n) unless xp?
    $game_party.public_send("gain_#{category}",item.id,n)
  end

  # Remember a window the moment it exists. If the game's scripts then make it
  # raise before render_window stores it, render_window disposes it.
  def track(win)
    @partial = win
  end

  def discard_partial
    win, @partial = @partial, nil
    win.dispose if win && !win.disposed?
  rescue StandardError => e
    log("dispose #{@page}: #{e.message}")
  end

  def command_window(labels,width)
    unless Window_Command.method_defined?(:add_command)
      return Window_Command.new(width,labels)
    end
    klass = Class.new(Window_Command) do
      define_method(:window_width) { width }
      define_method(:make_command_list) { labels.each { |label| add_command(label,:rpgrimoire) } }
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
      list = track(klass.new(0,0,width,height))
      list.refresh
      return list
    end
    list = track(Window_Selectable.new(0,0,width,height))
    list.instance_variable_set(:@column_max,1)
    list.instance_variable_set(:@item_max,data.length)
    if xp?
      list.contents = Bitmap.new(width-32,32*data.length)
      data.each_with_index do |item,i|
        list.draw_item_name(item,0,i*32)
        list.contents.draw_text(0,i*32,width-32,32,owned(item).to_s,2)
      end
      return list
    end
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
    win = track(xp? ? klass.new : klass.new(0,Graphics.height-height,height))
    win.y = Graphics.height-height
    win.height = height
    win.width = width
    xp? ? win.contents = Bitmap.new(width-32,height-32) : win.create_contents
    win.set(@item,@max,0)
    win
  end

  def message_window
    win = track(Window_Message.new)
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
    long = [:switches,:variables].include?(@page)
    offset = long ? @row/10*10 : 0
    token = [@page,@list.object_id,@digits.dup,offset]
    if @token != token
      close_native
      return false unless @page
      width = Graphics.width*47/100
      @window = case @page
      when :message then message_window
      when :switches,:variables then command_window(@list.slice(offset,10),Graphics.width*3/4)
      when :number then shop_window(width,Graphics.height/3)
      when :custom then command_window([@digits+'|'],width)
      when :items,:weapons,:armors
        @list.first.is_a?(String) ? command_window(@list,width) : inventory_window(width,Graphics.height*2/3)
      else
        command_window(@list,[@list.map(&:size).max*11+32,Graphics.width/4].max)
      end
      @partial = nil
      @window.z = 95000
      @window.visible = true
      @token = token
    end
    return false unless @window
    if @page == :number
      @window.instance_variable_set(:@number,@amount)
      @window.refresh
    elsif @page != :message
      @window.index = @row-offset
      @window.send(:update_cursor) if @window.respond_to?(:update_cursor,true)
      @window.send(:update_cursor_rect) if @window.respond_to?(:update_cursor_rect,true)
    end
    true
  rescue StandardError => e
    log("generic #{@page}: #{e.message}")
    close_native
    discard_partial
    false
  end

  def close_native
    @window.dispose if @window && !@window.disposed?
    @window = @token = nil
  end
end
