require File.expand_path("../native_windows.rb", __FILE__)
require File.expand_path('../native_input.rb', __FILE__)
require File.expand_path('../navigation.rb', __FILE__)
# Loaded before the game's scripts. No scene replacement, files or threads.
module RPGLaunchSpeed
  extend self
  def log(message)
    STDERR.puts("[rpgl-speed] #{message}")
  rescue StandardError
    nil
  end

  def install
    return if @installed
    v, cycle, hold, factor, hud, bar, wand, show, mode, seconds, floating, lang = ENV['RPGL_SPEED'].to_s.split(':')
    return log('invalid contract') unless v == 'v1' && RPGLaunchInput.available?(:pressex?)
    @cycle, @hold, @bar, @wand = [cycle, hold, bar || 'F6', wand || 'F10'].map { |s| s.upcase.to_sym }
    @factor = factor.to_i
    @mode = hud == '1' ? (mode || 'toolbar') : 'off'
    @duration = (seconds || '2').to_i
    @initial = false
    @float = floating == '1'
    @game = @float
    @lang = lang == 'pt-BR' ? 1 : 0
    @keys = {}
    @auto_mode, @delay, keep = ENV["RPGL_SPEED"].split(":")[12,3]
    @auto_mode ||= "double"
    @delay = (@delay || 100).to_i
    @keep = keep == "1"
    @opacity = 180
    @buffer, @scroll = '', 0
    @locked = @rate = 1
    @row = @skip = @index = @actor = 0
    @installed = true
    # Later game aliases copy this wrapper. Never dispatch to Graphics.update
    # by name here: a subsequent alias would send us back to ourselves.
    original = Graphics.method(:update)
    Graphics.define_singleton_method(:update) do |*args, &block|
      next if RPGLaunchSpeed.tick
      result = original.call(*args, &block)
      while RPGLaunchSpeed.modal?
        RPGLaunchInput.read(:update)
        RPGLaunchSpeed.tick
        result = original.call(*args, &block)
      end
      result
    end
    log("installed #{@bar} #{@wand} mode=#{@mode}")
  rescue StandardError => e
    log(e.message)
  end

  def edge(k, state = RPGLaunchInput.read(:pressex?, k))
    old = @keys[k]
    @keys[k] = state
    state && !old
  end

  def uses_key?(key)
    [@bar, @wand, @cycle, @hold].include?(key)
  end

  def cycle
    @locked = @locked % 4 + 1
  end

  def now
    Process.clock_gettime(Process::CLOCK_MONOTONIC)
  end

  def rate
    cycle if edge(@cycle)
    n = RPGLaunchInput.read(:pressex?, @hold) ? @factor : @locked
    return if @rate == n
    @rate = n
    @skip = 0
    @expires = now + @duration if @mode != "off"
    log("#{n}x base=#{Graphics.frame_rate} stride=#{n}")
  end

  MAIN = ['Level Up','Gain Gold','Get Items','Get Weapons','Get Armors','Cancel']
  LEVEL = ['1 Level','5 Level','10 Level','100 Level','Level Down','Custom','Cancel']
  GOLD = ['100 G','1K G','10K G','100K G','1M G','Custom','Cancel']
  PAGES = %i[level gold items weapons armors]
  ICONS = [
    %w[1000001 0100010 0010100 0001000 0010100 0100010 1000001],
    %w[0111110 1000001 1000000 1000000 1000111 1000011 0111101],
    %w[0001001 0011010 1101001 1001101 1101001 0011010 0001001],
    %w[0000000 1111111 1000001 1010101 1000001 1111111 0000000],
    %w[1001000 0100100 0010010 0001001 0010010 0100100 1001000],
    %w[0100010 1110101 0101010 0010100 0101010 1010111 0100010],
    %w[0011100 1110111 1001001 1010101 1001001 1110111 0011100]
  ]
  def go(page,row=0)
    @repeat = RPGLaunchNav::Repeat.new(@auto_mode,@delay)
    @page, @row, @digits = page,row,''
    @game = false if page
    @list = case page
    when :main then MAIN
    when :level then LEVEL
    when :gold then GOLD
    when :items,:weapons,:armors
      {items: $data_items,weapons: $data_weapons,armors: $data_armors}[page].to_a.compact.reject { |i| i.name.to_s.empty? }
    when :quit then ['Quit game?','Cancel']
    when :help then ["#{@bar} Toolbar", "#{@wand} Menu", "#{@cycle} Speed", "#{@hold} Turbo",'Insert / Delete','Cancel']
    when :settings then ["Speed #{@locked}x", "Opacity #{@opacity}","Scroll #{@auto_mode}","Delay #{@delay} ms","Keep #{@keep}",'Cancel']
    when :volume then ['Volume +','Volume -','Cancel']
    else [] end
    @list = ['Cancel'] if PAGES.include?(page) && @list.empty?
  end

  def back
    if @page == :number || @page == :custom
      go(@parent,@saved)
    elsif PAGES.include?(@page)
      go(:main,PAGES.index(@page))
    else
      @open = false unless @page
      go(nil)
    end
  end

  def tool(i)
    @index = i
    case i
    when 0 then go(:quit,1)
    when 1 then raise Reset if defined?(Reset)
    when 2 then go(:volume)
    when 3 then go(:help)
    when 4 then cycle; rate
    when 5 then go(:main)
    when 6 then go(:settings)
    end
  end

  def owned(item)
    $game_party.item_number(item)
  end
  def add(item,n)
    $game_party.gain_item(item,n)
  end
  def confirm
    return back if @list[@row] == 'Cancel'
    case @page
    when :quit then exit
    when :help then back
    when :volume
      if defined?(Audio) && Audio.respond_to?(:master_volume=) && Audio.respond_to?(:master_volume)
        Audio.master_volume = (Audio.master_volume + (@row.zero? ? 10 : -10)).clamp(0,100)
      else
        log('master volume unavailable')
      end
    when :settings
      case @row
      when 0 then cycle; rate
      when 1 then @opacity = @opacity >= 240 ? 100 : @opacity+20
      when 2 then @auto_mode = {'double'=>'single','single'=>'off','off'=>'double'}[@auto_mode]
      when 3 then @delay = @delay >= 200 ? 50 : @delay+50
      when 4 then @keep = !@keep
      end
      go(:settings,@row)
    when :main then go(PAGES[@row])
    when :items,:weapons,:armors
      @item = @list[@row]
      @max = ($game_party.respond_to?(:max_item_number) ? $game_party.max_item_number(@item) : 99) - owned(@item)
      return if @max <= 0
      @parent,@saved,@amount = @page,@row,1
      go(:number)
    when :level,:gold
      @parent,@saved = @page,@row
      return go(:custom) if @row == 5
      grant((@page == :level ? [1,5,10,100,-1] : [100,1000,10000,100000,1000000])[@row])
    when :custom then grant(@digits.to_i) if @digits.to_i > 0
    when :number then grant(@amount)
    when :message
      @open = @keep
      @keep ? back_to_list : go(nil)
    end
  end
  def back_to_list
    go(@parent,@saved)
  end
  def grant(n)
    p = $game_party
    case @parent
    when :level
      a = (p.respond_to?(:members) ? p.members : p.actors).first
      return unless a
      target = [a.level+n,1].max
      a.respond_to?(:change_level) ? a.change_level(target,false) : a.level = target
      name = a.name.to_s.match?(/\A[ -~À-ÿ]+\z/) ? a.name : 'Player'
      @message = "#{name} is Level #{a.level} now."
    when :gold
      old = p.gold.to_i
      p.gain_gold(n)
      @message = "#{p.gold-old} G obtained"
    else
      old = owned(@item)
      add(@item,n)
      @message = "#{@item.name} x#{owned(@item)-old} obtained"
    end
    go(:message)
  end

  def controls
    rate
    toggle,wand = edge(@bar),edge(@wand)
    if toggle || wand
      @open = wand || !@open
      @game = @float
      go(wand ? :main : nil)
    end
    return paint unless @open
    unless @page
      @float = @game = !@float if edge(:INSERT)
      @game = !@game if edge(:DELETE) && @float
    end
    if !@game
      size = Graphics.respond_to?(:width) ? Graphics.width : 544
      @side = (size*0.06).round
      @gap = (size*0.018).round
      @left = (size-7*@side-6*@gap)/2
      @top = @page ? 0 : (Graphics.respond_to?(:height) ? Graphics.height*0.11 : 46).to_i
      if RPGLaunchInput.available?(:mouse_x) && Input.const_defined?(:MOUSELEFT) && edge(:mouse,RPGLaunchInput.read(:press?,Input::MOUSELEFT))
        x,y = RPGLaunchInput.read(:mouse_x)-@left,RPGLaunchInput.read(:mouse_y)-@top
        tool(x/(@side+@gap)) if x.between?(0,size-2*@left-1) && y.between?(0,@side) && x%(@side+@gap)<@side
      end
      keys = %i[RETURN ESCAPE Z X UP DOWN LEFT RIGHT HOME END NUMBER_6 PAGEUP PAGEDOWN BACKSPACE] + (0..9).map { |i| i.to_s.to_sym }
      tapped = keys.select { |k| edge(k) }.first
      held = %i[UP DOWN LEFT RIGHT].find { |k| @keys[k] }
      wheel = RPGLaunchInput.read(:scroll_v).to_i
      if @repeat.auto && tapped
        @repeat.poll(tapped,true,now,false)
      elsif @page == :main && tapped == :NUMBER_6 && $game_player.respond_to?(:through=)
        $game_player.through = !$game_player.through
      elsif [:ESCAPE,:X].include?(tapped)
        @page == :message ? confirm : back
      elsif [:RETURN,:Z].include?(tapped)
        @page ? confirm : tool(@index)
      elsif @page == :custom
        @digits.chop! if tapped == :BACKSPACE
        @digits << tapped.to_s if tapped.to_s =~ /^\d$/ && @digits.size < 7
      else
        k = @repeat.poll(tapped || held,!!tapped,now,@page && @page != :number)
        k = wheel > 0 ? :UP : :DOWN unless wheel.zero?
        if !@page
          @index = (@index + {RIGHT:1,LEFT:-1}.fetch(k,0))%7
        elsif @page == :number
          @amount = RPGLaunchNav.quantity(@amount,k,@max)
        elsif k
          delta = {UP:-1,DOWN:1,HOME:-@list.size,END:@list.size,PAGEUP:-10,PAGEDOWN:10}[k]
          if delta
            prev = @row
            @row = RPGLaunchNav.move(@row,delta,@list.size,tapped && delta.abs == 1 && !@repeat.auto)
            go(@page,@row) if prev == @row && @repeat.auto
          end
        end
      end
    end
    paint
  end

  def generic(b)
    log('generic window') unless @generic
    @generic = true
    rows = @list.map { |i| i.is_a?(String) ? i : "#{i.name}  #{owned(i)}" }
    rows = [@message] if @page == :message
    rows = ["#{@item.name} × #{@amount}", '0 G'] if @page == :number
    rows = [@digits+'▏'] if @page == :custom
    start = [@row-9,0].max
    h = [rows.size,10].min*28+16
    y = [:message,:number].include?(@page) ? Graphics.height-h : 0
    w = @page == :message ? Graphics.width : Graphics.width*47/100
    b.fill_rect(0,y,w,h,Color.new(205,215,230))
    b.fill_rect(3,y+3,w-6,h-6,Color.new(15,19,32))
    rows.drop(start).take(10).each_with_index do |s,i|
      top = y+8+i*28
      b.fill_rect(7,top,w-14,28,Color.new(66,83,118)) if start+i == @row && ![:message,:number].include?(@page)
      b.draw_text(10,top,w-20,28,s,0)
    end
  end
  def paint
    return unless defined?(Sprite) && defined?(Bitmap) && Graphics.respond_to?(:height)
    toast = @expires && now < @expires
    state = [@open,@page,@row,@amount,@digits.dup,@index,@rate,toast,@opacity,@list,@message,@game]
    return if @state == state
    @state = state
    native = render_window
    @sprite.visible = false if @sprite
    @shade.visible = false if @shade
    return unless @open || toast
    @sprite ||= Sprite.new
    @sprite.z = 99999
    @sprite.visible = true
    b = @sprite.bitmap ||= Bitmap.new(Graphics.width,Graphics.height)
    b.clear
    if @open && @page
      if @page != :message
        @shade ||= Sprite.new
        @shade.z = 90000
        @shade.visible = true
        @shade.bitmap ||= Bitmap.new(Graphics.width,Graphics.height)
        @shade.bitmap.fill_rect(0,0,Graphics.width,Graphics.height,Color.new(0,0,0,128))
      end
      generic(b) unless native
    end
    b.draw_text(0,Graphics.height-40,Graphics.width,30,"#{@rate}x",1) if toast
    return unless @open && @side
    ICONS.each_with_index do |rows,i|
      x = @left+i*(@side+@gap)
      y = @top
      bg = !@game && !@page && @index == i ? 87 : 35
      b.fill_rect(x+1,y,@side-2,@side,Color.new(bg,bg,bg,@opacity))
      color = i == 4 && @rate > 1 ? Color.new(0,240,50) : Color.new(255,255,255)
      s = (@side/9).clamp(1,10)
      inset = (@side-7*s)/2
      rows.each_with_index do |line,r|
        line.chars.each_with_index { |v,c| b.fill_rect(x+inset+c*s,y+inset+r*s,s,s,color) if v == '1' }
      end
    end
  end
  def tick
    return false if @disabled
    controls
    # Old bindings without a writable counter can only request a frame rate.
    unless Graphics.respond_to?(:frame_count=)
      @base = Graphics.frame_rate if Graphics.frame_rate != @written
      Graphics.frame_rate = @base * @rate
      @written = Graphics.frame_rate
      return false
    end
    if modal? || @skip.zero?
      @skip = modal? ? 0 : @rate-1
      return false
    end
    Graphics.frame_count += 1
    @skip -= 1
    true
  rescue StandardError => e
    @open = false
    @disabled = true
    @rate = @locked = 1
    log("disabled 1x: #{e.message}")
    Graphics.frame_rate = @base if @base && Graphics.frame_rate == @written
    @sprite.visible = false if @sprite && !@sprite.disposed?
    @shade.visible = false if @shade
    false
  end

  def modal?
    @open && !@game && RPGLaunchInput.available?(:update)
  end
end
RPGLaunchSpeed.install
