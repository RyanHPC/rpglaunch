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
    @initial = show == '1'
    @float = floating == '1'
    @game = @float
    @lang = lang == 'pt-BR' ? 1 : 0
    @colors, @keys, @steps = {}, {}, {gold: 1000, other: 1}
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
    @expires = now + @duration if @mode != 'off' && (@mode != 'toolbar' || !@open)
    log("#{n}x base=#{Graphics.frame_rate} stride=#{n}")
  end

  def click
    return unless RPGLaunchInput.available?(:mouse_x) && Input.const_defined?(:MOUSELEFT)
    if edge(:mouse, RPGLaunchInput.read(:press?, Input::MOUSELEFT))
      [RPGLaunchInput.read(:mouse_x) - (Graphics.width-348)/2, RPGLaunchInput.read(:mouse_y)]
    end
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

  # Logical coordinates are shared with the NW canvas. No Window or game skin.
  ICONS = [[0,36,54,63,54,36,0], [17,56,17,2,4,10,16], [0,54,54,54,54,54,0],
           [119,65,65,0,65,65,119], [0,127,85,107,65,127,0], [0,34,20,8,20,34,0],
           [24,26,1,60,126,126,0], [8,28,62,8,8,8,8], [28,34,73,73,73,34,28],
           [28,20,127,65,93,93,127], [28,42,73,127,73,42,28], [18,127,18,0,36,127,36],
           [65,69,85,85,85,85,127], [0,16,8,4,8,16,0]]
  CATALOG = %i[items weapons armors switches variables]
  LABELS = {
    main: ['Cheats','Cheats'], group: ['Party','Grupo'], level: ['Level','Nível'],
    gold: ['Gold','Ouro'], bag: ['Items','Itens'], world: ['World','Mundo'],
    system: ['System','Sistema'], speed: ['Speed','Velocidade'], numeric: ['Numeric panel','Painel numérico'],
    actor: ['Actor','Personagem'], heal: ['Heal party','Curar grupo'], stats: ['Attributes','Atributos'],
    items: ['Items','Itens'], weapons: ['Weapons','Armas'], armors: ['Armor','Armaduras'],
    switches: ['Switches','Switches'], variables: ['Variables','Variáveis'], encounter: ['Encounters','Encontros'],
    pause: ['Resume','Retomar'], help: ['Shortcuts','Atalhos'], search: ['Search','Buscar'],
    step: ['Step','Passo'], game: ['Game','Jogo'], blocked: ['Paused','Pausado'],
    empty: ['No results','Sem resultados'], start: ['Load a game','Carregue um jogo'],
    unavailable: ['Unavailable','Indisponível'], walk: ['Walk through','Atravessar'],
    refill: ['Refill HP/MP','Repor HP/MP'], back: ['Back','Voltar'], mode: ['Mode','Modo']
  }.freeze
  def t(key)
    LABELS.fetch(key)[@lang]
  end

  def safe(value)
    value.to_s.scrub('?').gsub(/[^ -~\u00a0-\u00ff]/) { |c| 'U+%04X' % c.ord }
  end

  def notify(text)
    @note, @until = text, now + 1.6
    log(text)
  end

  def go(page, row = 0)
    finish_text
    @page, @row, @scroll, @query, @catalog = page, row, 0, '', nil
    @note = @held = nil
  end

  def back
    parent = {items: :bag, weapons: :bag, armors: :bag, switches: :system, variables: :system, stats: :group}[@page]
    if !@page || @page == :pause
      @open = false
      go(nil)
    elsif [:main,:help].include?(@page)
      go(nil)
    else
      go(parent || :main)
    end
  end

  def catalog
    return @catalog if @catalog
    data = case @page
           when :items then $data_items
           when :weapons then $data_weapons
           when :armors then $data_armors
           else $data_system.public_send(@page)
           end
    @catalog = []
    data.each_with_index do |obj, id|
      next if id.zero? || !obj
      name = obj.respond_to?(:name) ? obj.name.to_s : obj.to_s
      next if name.empty? && obj.respond_to?(:name)
      next unless "#{id} #{name} #{safe(name)}".downcase.include?(@query.downcase)
      @catalog << [id, "#{id}  #{safe(name)}", obj]
    end
    @catalog
  end

  def rows
    return [[:pause,t(:pause)]] if @page == :pause
    if @page == :help
      return [[:back,"#{@bar}   /   #{@wand}"], [:back,"#{@cycle}   /   #{@hold}"],
              [:back,"Insert  #{t(:mode)}   /   Delete  #{@lang == 1 ? 'Foco' : 'Focus'}"]]
    end
    return [[:back,t(:start)]] unless $game_party && !party.empty?
    @actor %= party.size
    @target = party[@actor]
    if CATALOG.include?(@page)
      return catalog.empty? ? [[:back,t(:empty)]] : catalog
    end
    case @page
    when :numeric
      status = @walk ? ($game_player.respond_to?(:through) && $game_player.through) : @boost == @target
      return [[3,"2/3  #{t(@walk ? :walk : :refill)}"],[5,"4/5  #{safe(@target.name)}"],[6,"6  Status",status ? 'ON' : 'OFF']]
    when :stats
      attrs = @target.respond_to?(:add_param) ? %i[mhp mmp atk def mat mdf agi luk] : %i[maxhp maxmp maxsp str dex atk def spi agi int]
      return attrs.select { |k| @target.respond_to?(k) && (@target.respond_to?(:add_param) || @target.respond_to?("#{k}=")) }.map { |k| [k,k.to_s.upcase,@target.public_send(k)] }.then { |a| a.empty? ? [[:back,t(:unavailable)]] : a }
    end
    keys = {main: %i[group level gold bag world system speed numeric], group: %i[actor level heal stats],
            bag: %i[items weapons armors], world: [:encounter], system: %i[switches variables numeric], speed: [:rate]}[@page]
    keys.map do |k|
      value = case k
              when :actor then safe(@target.name)
              when :level then @target.level if @target.respond_to?(:level)
              when :gold then $game_party.gold
              when :rate then "#{@rate}x"
              when :encounter then $game_system.encounter_disabled ? 'OFF' : 'ON'
              end
      [k,t(k == :rate ? :speed : k),value]
    end
  rescue StandardError => e
    log(e.message)
    [[:back,t(:unavailable)]]
  end

  def current_step(key)
    @steps[key == :gold ? :gold : :other]
  end

  def editable?(key)
    key != :back && ([:gold,:level].include?(key) || [:stats,:items,:weapons,:armors,:variables].include?(@page))
  end

  def act(row, dir = 1)
    key, label, item = row
    delta = dir * current_step(key)
    a = @target
    return back if [:pause,:back].include?(key)
    if @page == :numeric
      numeric(key)
      return notify(@note == 'Unavailable' ? t(:unavailable) : rows.fetch(@row)[1..].join(' '))
    end
    case key
    when :group,:bag,:world,:system,:speed,:numeric,:stats,*CATALOG then return go(key)
    when :actor then @actor += dir; return notify(safe(party[@actor % party.size].name))
    when :heal then party.each(&:recover_all)
    when :rate then cycle; rate
    when :encounter then $game_system.encounter_disabled = !$game_system.encounter_disabled
    when :gold
      before = $game_party.gold.to_i
      $game_party.gain_gold(delta)
      delta = $game_party.gold - before
    when :level
      before = a.level
      level = (before + delta).clamp(1, a.respond_to?(:max_level) ? a.max_level : 99)
      a.respond_to?(:change_level) ? a.change_level(level,false) : a.level = level
      delta = a.level - before
    else
      case @page
      when :stats
        if a.respond_to?(:add_param)
          a.add_param(%i[mhp mmp atk def mat mdf agi luk].index(key), delta)
        else
          a.public_send("#{key}=",item + delta)
        end
        delta = a.public_send(key) - item
      when :switches,:variables
        if @page == :switches
          $game_switches[key] = !$game_switches[key]
        else
          $game_variables[key] += delta
        end
        $game_map.need_refresh = true if $game_map.respond_to?(:need_refresh=)
      else
        if $game_party.respond_to?(:members)
          before = $game_party.item_number(item) if $game_party.respond_to?(:item_number)
          $game_party.gain_item(item,delta)
          delta = $game_party.item_number(item) - before if before
        else
          $game_party.public_send([:gain_item,:gain_weapon,:gain_armor][CATALOG.index(@page)],item.id,delta)
        end
      end
    end
    notify(editable?(key) ? format('%+d %s',delta,label) : "OK  #{label}")
  rescue StandardError => e
    log(e.message)
    notify(t(:unavailable))
  end

  def finish_text
    RPGLaunchInput.read(:text_input=, @old_mode) if @edit
    @edit = nil
  end

  def edit(kind, key)
    unless RPGLaunchInput.available?(:gets) && RPGLaunchInput.available?(:text_input=)
      return notify(t(:unavailable))
    end
    @old_mode = !!RPGLaunchInput.read(:text_input)
    RPGLaunchInput.read(:text_input=,true)
    RPGLaunchInput.read(:gets)
    @edit, @buffer, @field = kind, kind == :search ? @query.dup : '', key
  end

  def typing(keys)
    chunk = RPGLaunchInput.read(:gets).to_s
    @buffer << (@edit == :search ? chunk : chunk.gsub(/[^0-9]/,''))
    @buffer = @buffer[0, @edit == :search ? 48 : 7]
    @buffer.chop! if keys[:BACKSPACE]
    return finish_text if keys[:ESCAPE]
    return unless keys[:RETURN]
    if @edit == :search
      @query, @catalog, @row, @scroll = @buffer, nil, 0, 0
    elsif @buffer.to_i > 0
      @steps[@field] = @buffer.to_i
    end
    finish_text
  end

  def movement
    dir = (RPGLaunchInput.read(:pressex?,:DOWN) ? 1 : 0) - (RPGLaunchInput.read(:pressex?,:UP) ? 1 : 0)
    if @held != dir
      @held, @start, @next = dir, now, now + 0.32
      return dir
    end
    return 0 if dir.zero? || now < @next
    @next = now + RPGLaunchNav.interval(now - @start)
    dir
  end

  def tool(index)
    @index = index
    go(nil)
    case index
    when 0 then cycle; rate
    when 1 then go(:main)
    when 2 then go(:pause)
    when 3 then Graphics.fullscreen = !Graphics.fullscreen
    when 4 then go(:help)
    when 5 then @open = false
    end
  rescue StandardError => e
    log(e.message)
    notify(t(:unavailable))
  end

  def controls
    rate
    toggle, wand = edge(@bar), edge(@wand)
    if toggle || wand || @initial
      @open = wand || (!@open && (toggle || @initial))
      @initial = false
      @game = @float
      wand ? tool(1) : go(nil)
    end
    return paint unless @open
    if edge(:INSERT)
      @float = !@float
      @game = @float
    end
    @game = !@game if edge(:DELETE) && @float
    finish_text if @game
    @held = nil if @game
    @visible = Graphics.respond_to?(:height) ? ((Graphics.height - 156)/32).clamp(2,8) : 8
    unless @game
      keys = %i[RETURN ESCAPE BACKSPACE LEFT RIGHT PAGEUP PAGEDOWN HOME END S D F Z X].to_h { |k| [k,edge(k)] }
      point = click
      if @edit
        typing(keys)
      elsif keys[:ESCAPE] || keys[:X]
        back
      elsif point && point[0].between?(6,341) && point[1].between?(6,49)
        tool((point[0]-6)/56)
      elsif @page
        navigate(keys, point)
      else
        @index = (@index + (keys[:RIGHT] ? 1 : 0) - (keys[:LEFT] ? 1 : 0)) % 6
        tool(@index) if keys[:RETURN] || keys[:Z]
      end
    end
    paint
  end

  def navigate(keys, point)
    list = rows
    @row += movement - RPGLaunchInput.read(:scroll_v).to_i
    @row += @visible if keys[:PAGEDOWN]
    @row -= @visible if keys[:PAGEUP]
    @row = 0 if keys[:HOME]
    @row = list.size-1 if keys[:END]
    hit = point && point[0].between?(8,339) && point[1].between?(104,103+32*@visible)
    if hit
      i = (point[1]-104+@scroll.round)/32
      hit = i < list.size
      @row = i if hit
    end
    @row = @row.clamp(0,list.size-1)
    key = list[@row][0]
    field = key == :gold ? :gold : :other
    if @page == :numeric && key != :back
      (2..6).each { |n| return act([n]) if edge("NUMBER_#{n}".to_sym) }
    end
    if keys[:F] && CATALOG.include?(@page)
      edit(:search,field)
    elsif keys[:D] && editable?(key)
      edit(:step,field)
    elsif keys[:S] && editable?(key)
      @steps[field] = RPGLaunchNav.step(@steps[field],field == :gold)
    elsif keys[:RIGHT] && @page == :main && @row.zero?
      @row = 6 # legacy jump before the numeric panel
    elsif keys[:LEFT] || keys[:RIGHT]
      editable?(key) || key == :actor ? act(list[@row],keys[:LEFT] ? -1 : 1) : (keys[:LEFT] ? back : act(list[@row]))
    elsif hit || keys[:RETURN] || keys[:Z]
      act(list[@row])
    end
  end

  BG = '101A2C'
  LIGHT = 'EFF6FF'
  MUTED = 'A6B8D0'
  MINT = '5EEAC2'
  LINE = '293A51'
  def color(hex)
    @colors[hex] ||= Color.new(*hex.scan(/../).map(&:hex))
  end

  def box(x,y,w,h,c,r = 0)
    @b.fill_rect(x+r,y,w-2*r,h,color(c))
    r.times do |i|
      inset = r - Math.sqrt(r*r - (r-i-0.5)**2).round
      [x+i,x+w-1-i].each { |xx| @b.fill_rect(xx,y+inset,1,h-2*inset,color(c)) }
    end
  end

  def text(x,y,w,h,str,c = LIGHT,size = 17,align = 0)
    @b.font.color = color(c) if @b.font.respond_to?(:color=)
    @b.font.size = size
    @b.draw_text(x,y,w,h,str.to_s[0, (w/(size*0.49)).floor],align)
  end

  def icon(index,x,y,c)
    ICONS[index].each_with_index do |bits,j|
      7.times { |i| box(x+i*2,y+j*2,2,2,c) if bits[6-i] == 1 }
    end
  end

  def paint
    return unless defined?(Sprite) && Graphics.respond_to?(:width)
    toast = @expires && now < @expires
    unless @open || toast
      @sprite.visible = false if @sprite && !@sprite.disposed?
      @painted = nil
      return
    end
    if !@sprite || @sprite.disposed?
      @sprite = Sprite.new
      @sprite.z = 999999
      @b = @sprite.bitmap = Bitmap.new(348,420)
      @b.font.name = ['Noto Sans','DejaVu Sans','Arial'] if @b.font.respond_to?(:name=)
      @b.font.outline = false if @b.font.respond_to?(:outline=)
      @b.font.shadow = false if @b.font.respond_to?(:shadow=)
      @painted = nil
    end
    @sprite.visible = true
    @sprite.x = (Graphics.width - 348)/2
    list = @page ? rows : []
    @row = @row.clamp(0,[list.length-1,0].max)
    @scroll = RPGLaunchNav.advance(@scroll,@row,list.size,@visible) if @page
    @note = nil if @note && now >= @until
    state = [@open,@game,@float,@rate,toast,@page,@row,@index,@scroll.round,@visible,@note,@edit,@buffer.dup,@steps.dup,list.object_id]
    state[-1] = list if !CATALOG.include?(@page)
    return if state == @painted
    @painted = state
    @b.clear
    if @open
      box(0,4,348,48,BG,10)
      6.times do |i|
        active = !@game && @index == i
        box(8+i*56,10,52,36,'19453F',6) if active
        badge = i.zero? && %w[toolbar both].include?(@mode)
        icon(i,(badge ? 13 : 27)+56*i,21,active ? MINT : LIGHT)
        text(30,10,28,36,"#{@rate}x",MINT,16) if badge
      end
      if @page
        draw_panel(list)
      else
        box(74,57,200,25,BG,6)
        text(74,57,200,25,@game ? 'Del   Menu' : "Ins   #{t(:mode)}   /   Del   #{t(:game)}",MUTED,14,1)
      end
    end
    if toast && (!@open || %w[toast both].include?(@mode))
      box(146,5,56,34,BG,6)
      text(146,5,56,34,"#{@rate}x",MINT,18,1)
    end
  end

  def draw_panel(list)
    n = [list.size,@visible].min
    bottom = 104+n*32
    box(0,60,348,bottom-18,BG,10)
    title = @page == :main ? 'Cheats' : t(@page)
    text(16,60,190,44,title,LIGHT,21)
    focus = @game ? t(:game) : @float ? 'Menu' : t(:blocked)
    text(210,60,122,44,"#{focus}  /  #{@game || @float ? 'Del' : 'Ins'}",MINT,15,2)
    # Clip partially visible rows before compositing, not after drawing the header.
    surface = @b
    if surface.respond_to?(:blt) && defined?(Rect)
      @strip = Bitmap.new(348,256) if !@strip || @strip.disposed?
      @strip.clear
      @strip.font = surface.font if @strip.respond_to?(:font=)
      @b = @strip
    end
    list[(@scroll.round/32),n+1].to_a.each_with_index do |row,i|
      j = @scroll.round/32+i
      key,label,value = row
      y = 104+j*32-@scroll.round
      next if y + 30 <= 104 || y >= bottom
      y -= 104 unless surface.equal?(@b)
      active = j == @row && !@game
      c = active ? MINT : LIGHT
      box(9,y,328,30,'19453F',6) if active
      id = {group:6,level:7,gold:8,bag:9,world:10,system:11,speed:0,numeric:12}[key] || 13
      icon(id,19,y+8,active ? MINT : MUTED)
      value = case @page
              when :items,:weapons,:armors then nil
              when :switches then key == :back ? nil : ($game_switches[key] ? 'ON' : 'OFF')
              when :variables then key == :back ? nil : safe($game_variables[key])
              else value
              end
      text(45,y,value ? 176 : 258,30,label,c)
      if value
        text(222,y,99,30,value,c,16,2)
      elsif key != :back
        icon(13,310,y+8,MUTED)
      end
    end
    unless surface.equal?(@b)
      @b = surface
      @b.blt(0,104,@strip,Rect.new(0,0,348,n*32))
    end
    if list.size > n
      h = [10,32*n*n/list.size].max
      box(341,104+(@scroll.round*(32*n-h)/(32*(list.size-n))),2,h,MINT)
    end
    box(12,bottom+2,324,1,LINE)
    key = list[@row][0]
    tip = editable?(key) ? "S #{t(:step)} #{current_step(key)}   D #   < >" : "Enter OK    Esc #{t(:back)}"
    tip += "   F #{t(:search)}" if CATALOG.include?(@page)
    tip = @note if @note
    tip = "#{t(@edit)}: #{safe(@buffer)}_" if @edit
    text(12,bottom+4,324,34,tip,@note || @edit ? MINT : MUTED,15,1)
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
    finish_text
    false
  end

  def modal?
    @open && !@game && RPGLaunchInput.available?(:update)
  end
end
RPGLaunchSpeed.install
