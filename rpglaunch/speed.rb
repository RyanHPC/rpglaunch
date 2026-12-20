require File.expand_path('../native_input.rb', __FILE__)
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
    v, cycle, hold, factor, hud, bar, wand, show, mode, seconds, floating = ENV['RPGL_SPEED'].to_s.split(':')
    return log('invalid contract') unless v == 'v1' && RPGLaunchInput.available?(:pressex?)
    @cycle, @hold, @bar, @wand = [cycle, hold, bar || 'F6', wand || 'F10'].map { |s| s.upcase.to_sym }
    @factor = factor.to_i
    @mode = hud == '1' ? (mode || 'toolbar') : 'off'
    @duration = (seconds || '2').to_i
    @initial = show == '1'
    @float = floating == '1'
    @game = @float
    @keys = {}
    @locked = @rate = 1
    @skip = @index = @actor = 0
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
    @expires = now + @duration if @mode != 'off' && (@mode != 'toolbar' || !@open)
    log("#{n}x base=#{Graphics.frame_rate} stride=#{n}")
  end

  # Compact white pixel glyphs: speed, wand, pause, fullscreen, keys, collapse.
  ICONS = [[0,36,18,9,18,36,0], [17,56,17,2,4,10,16], [0,54,54,54,54,54,0],
           [119,65,65,0,65,65,119], [0,127,85,107,65,127,0], [0,0,8,20,34,65,0]]
  def paint
    return unless defined?(Sprite) && Graphics.respond_to?(:width)
    toast = @expires && now < @expires
    unless @open || toast
      @sprite.visible = false if @sprite && !@sprite.disposed?
      @painted = nil
      return
    end
    state = [Graphics.width, @open, @index, @rate, toast, @game, @float]
    if !@sprite || @sprite.disposed?
      @sprite = Sprite.new
      @sprite.z = 999999
      @sprite.bitmap = Bitmap.new(300, 100)
    elsif state == @painted
      return
    end
    @sprite.visible = true
    @painted = state
    @sprite.x = (Graphics.width - 300) / 2
    b = @sprite.bitmap
    b.clear
    dark = Color.new(20, 18, 37, 238)
    white = Color.new(255,255,255)
    b.font.size = 18
    if @open
      b.fill_rect(0,0,300,48,dark)
      b.fill_rect(@index*50,0,50,48,Color.new(100,65,195))
      ICONS.each_with_index do |rows, i|
        rows.each_with_index do |bits,y|
          7.times { |x| b.fill_rect(i*50+15+x*3, (i == 0 ? 3 : 13)+3*y,3,3,white) if bits[6-x] == 1 }
        end
      end
      b.draw_text(0,24,50,23,"#{@rate}x",1) if %w[toolbar both].include?(@mode)
      b.draw_text(0,49,300,22,@game ? 'Delete: Menu' : 'Insert: Mode',1)
    end
    if toast
      b.fill_rect(122,52,56,30,dark)
      b.draw_text(122,52,56,30,"#{@rate}x",1)
    end
  end

  def click
    return unless RPGLaunchInput.available?(:mouse_x) && Input.const_defined?(:MOUSELEFT)
    if edge(:mouse, RPGLaunchInput.read(:press?, Input::MOUSELEFT))
      [RPGLaunchInput.read(:mouse_x) - (Graphics.width-300)/2, RPGLaunchInput.read(:mouse_y)]
    end
  end

  def list
    @row = 0
    @page = :main
    @note = nil
    @open = true
    log('menu')
  end

  def party
    $game_party.respond_to?(:members) ? $game_party.members : $game_party.actors
  end

  def replenish
    return unless @boost && $game_party && party.include?(@boost) && @boost.hp > 0
    a = @boost
    hp = a.respond_to?(:mhp) ? a.mhp : a.maxhp
    a.hp = hp if a.hp < hp
    if a.respond_to?(:sp)
      a.sp = a.maxsp if a.sp < a.maxsp
    else
      mp = a.respond_to?(:mmp) ? a.mmp : a.maxmp
      a.mp = mp if a.mp < mp
    end
  rescue StandardError => e
    @boost = nil
    log("replenish disabled: #{e.message}")
  end

  def numeric(n)
    case n
    when 2,3 then @walk = !@walk
    when 4 then @actor -= 1
    when 5 then @actor += 1
    when 6
      if @walk
        $game_player.through = !$game_player.through
      else
        @boost = @boost == @target ? nil : @target
      end
    end
    log("numeric #{n}")
  rescue StandardError => e
    @note = 'Unavailable'
    log(e.message)
  end

  def rows
    return ['Resume'] if @page == :pause
    return ["#{@bar} Toolbar   #{@wand} Cheats", "#{@cycle} Speed   #{@hold} Turbo", 'Back'] if @page == :help
    return ['Start a game first', 'Cancel'] unless $game_party && !party.empty?
    @actor %= party.size
    @target = party[@actor]
    if @page == :numeric
      status = @walk ? ($game_player.respond_to?(:through) && $game_player.through) : @boost == @target
      return ["[2] #{@walk ? 'Walk through' : 'Refill HP/MP'} [3]", "[4] Actor: #{@target.name} [5]",
              "[6] Status: #{status ? 'ON' : 'OFF'}", 'Cancel']
    end
    if @page == :main
      ["Actor: #{@target.name}  >", 'Level Up', 'Gain Gold +1000', 'Get Items', 'Get Weapons',
       'Get Armors', 'Heal Party', 'Encounters: toggle', 'Numeric panel', 'Cancel']
    else
      @items ||= [$data_items, $data_weapons, $data_armors][@kind].compact.select { |i| !i.name.to_s.empty? }
      @items.map { |i| "#{i.id}  #{i.name} +1" } + ['Cancel']
    end
  end

  def choose(items)
    if @page == :help || @page == :pause || @row == items.size-1 || !$game_party || party.empty?
      @page == :items ? list : @page = nil
      return
    end
    if @page == :numeric
      numeric([3,5,6][@row])
      return
    end
    if @page == :items
      item = @items.fetch(@row)
      if $game_party.respond_to?(:actors) && !$game_party.respond_to?(:members)
        $game_party.public_send([:gain_item,:gain_weapon,:gain_armor][@kind], item.id, 1)
      else
        $game_party.gain_item(item, 1)
      end
    else
      case @row
      when 0 then @actor += 1
      when 1
        if @target.respond_to?(:change_level)
          @target.change_level(@target.level+1,false)
        else
          @target.level = @target.level+1
        end
      when 2 then $game_party.gain_gold(1000)
      when 3..5
        @kind, @page, @row, @items = @row-3, :items, 0, nil
        return
      when 6 then party.each(&:recover_all)
      when 8
        @page, @row = :numeric, 0
        return
      when 7 then $game_system.encounter_disabled = !$game_system.encounter_disabled
      end
    end
    @note = 'OK'
    log("action #{@page} #{@row}")
  rescue StandardError => e
    @note = 'Unavailable'
    log("action failed: #{e.message}")
  end

  def dispose_panel
    @panel.dispose if @panel && !@panel.disposed?
    @panel = nil
  end

  def panel(point)
    return dispose_panel unless @page
    unless @panel
      return @page = nil unless defined?(Window_Base)
      @panel = Window_Base.new((Graphics.width-308)/2, 54, 308, 254)
      @panel.z = 999998
      @panel.contents ||= Bitmap.new(276,222)
    end
    if @page == :numeric && $game_party && !party.empty?
      (2..6).each { |n| numeric(n) if edge("NUMBER_#{n}".to_sym) }
    end
    items = rows
    move = (edge(:DOWN) ? 1 : 0) - (edge(:UP) ? 1 : 0)
    move += (edge(:RIGHT) ? 7 : 0) - (edge(:LEFT) ? 7 : 0)
    @row = (@row + move) % items.size
    first = (@row / 7)*7
    b = @panel.contents
    b.clear
    b.font.size = 19
    b.draw_text(0,0,272,26,"RPGLaunch  #{@row+1}/#{items.size}  #{@note}")
    items[first,7].each_with_index do |text,i|
      b.fill_rect(0,28+i*27,272,27,Color.new(137,94,235,200)) if first+i == @row
      b.draw_text(6,28+i*27,260,27,text)
    end
    hit = false
    if point && point[0].between?(12,287) && point[1].between?(98,286)
      index = first + (point[1]-98)/27
      if index < items.length
        @row = index
        hit = true
      end
    end
    enter, z = edge(:RETURN), edge(:Z)
    choose(items) if hit || enter || z
    dispose_panel unless @page
  end

  def controls
    rate
    toggle, wand = edge(@bar), edge(@wand)
    if toggle || wand || @initial
      @open = wand || (!@open && (toggle || @initial))
      @initial = false
      @page = nil
      @game = @float
      list if wand
    end
    unless @open
      dispose_panel if @panel
      return paint
    end
    if edge(:INSERT)
      @float = !@float
      @game = @float
    end
    @game = !@game if edge(:DELETE) && @float
    return paint if @game
    point = click
    escape, cancel = edge(:ESCAPE), edge(:X)
    if escape || cancel
      if @page && !toggle
        @page == :items ? list : @page = nil
      else
        @open = false
        @page = nil
      end
    else
      hit = point && point[0].between?(0,299) && point[1].between?(0,47)
      unless @page
        @index = (@index + (edge(:RIGHT) ? 1 : 0) - (edge(:LEFT) ? 1 : 0)) % 6
      end
      if hit || (!@page && edge(:RETURN))
        @index = point[0]/50 if hit
        @page = nil
        @row = 0
        case @index
        when 0 then cycle; rate
        when 1 then list
        when 2 then @page = :pause
        when 3 then Graphics.fullscreen = !Graphics.fullscreen
        when 4 then @page = :help
        when 5 then @open = false
        end
        log("toolbar #{@index}")
      end
    end
    panel(point && point[1] >= 54 ? point : nil) if @page || @panel
    paint
  end

  def tick
    return false if @disabled
    replenish unless modal?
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
    dispose_panel
    false
  end

  def modal?
    @open && !@game && RPGLaunchInput.available?(:update)
  end
end
RPGLaunchSpeed.install
