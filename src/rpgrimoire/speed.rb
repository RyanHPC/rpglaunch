require File.expand_path("../native_windows.rb", __FILE__)
require File.expand_path('../native_input.rb', __FILE__)
require File.expand_path('../navigation.rb', __FILE__)
# Loaded before the game's scripts. No scene replacement, files or threads.
module RPGrimoireSpeed
  extend self
  def log(message)
    STDERR.puts("[rpgrimoire-speed] #{message}")
  rescue StandardError
    nil
  end

  def install
    return if @installed
    v, cycle, hold, factor, hud, bar, wand, show, mode, seconds, floating, lang = ENV['RPGRIMOIRE_SPEED'].to_s.split(':')
    return log('invalid contract') unless v == 'v1' && RPGrimoireInput.available?(:pressex?)
    @cycle, @hold, @bar, @wand = [cycle, hold, bar || 'F6', wand || 'F10'].map { |s| s.upcase.to_sym }
    @factor = factor.to_i
    @mode = hud == '1' ? (mode || 'toolbar') : 'off'
    @duration = (seconds || '2').to_i
    @float = floating == '1'
    @game = @float
    @pt = lang == 'pt-BR'
    @keys = {}
    @auto_mode, @delay, keep = ENV["RPGRIMOIRE_SPEED"].split(":")[12,3]
    @auto_mode ||= "double"
    @delay = (@delay || 100).to_i
    @keep = keep == "1"
    @opacity = 180
    @locked = @rate = 1
    @row = @skip = @index = 0
    @installed = true
    # Later game aliases copy this wrapper. Never dispatch to Graphics.update
    # by name here: a subsequent alias would send us back to ourselves.
    original = Graphics.method(:update)
    Graphics.define_singleton_method(:update) do |*args, &block|
      next if RPGrimoireSpeed.tick
      result = original.call(*args, &block)
      frozen_count = Graphics.frame_count if RPGrimoireSpeed.modal? && Graphics.respond_to?(:frame_count=)
      while RPGrimoireSpeed.modal?
        RPGrimoireInput.read(:update)
        RPGrimoireSpeed.tick
        result = original.call(*args, &block)
      end
      Graphics.frame_count = frozen_count if frozen_count
      result
    end
    hook_audio
    log("installed #{@bar} #{@wand} mode=#{@mode}")
  rescue StandardError => e
    log(e.message)
  end

  # mkxp-z has no master volume. Every release lets a *_play call set the level
  # of one sound, and playing the current BGM/BGS again only changes its level
  # (AudioStream::play). 2.4.2 adds a music-wide multiplier, bgm_set_volume.
  def hook_audio
    return unless defined?(Audio) && Audio.respond_to?(:bgm_play)
    @volume = 100
    @looping = {}
    @music_ratio = Audio.bgm_volume if Audio.respond_to?(:bgm_set_volume) && Audio.respond_to?(:bgm_volume)
    # Singleton methods, not prepend: a game's `alias` must not recurse.
    %i[bgm_play bgs_play me_play se_play].each do |name|
      wrap(name) { |original, args, block| RPGrimoireSpeed.play(name, original, args, &block) }
    end
    %i[bgm_stop bgm_fade bgs_stop bgs_fade __reset__].each do |name|
      wrap(name) do |original, args, block|
        RPGrimoireSpeed.forget(name, args)
        original.call(*args, &block)
      end
    end
    # F12 in the released mkxp-z builds stops audio in C++ (processReset),
    # without calling Audio.__reset__; only the exception is visible to Ruby.
    @reset_watch = TracePoint.new(:raise) do |tp|
      RPGrimoireSpeed.forget(:__reset__, []) if %w[Reset RGSSReset].include?(tp.raised_exception.class.name)
    end
    @reset_watch.enable
    return unless @music_ratio
    wrap(:bgm_set_volume) do |original, args, block|
      RPGrimoireSpeed.music_ratio(original, args, &block)
    end
    wrap(:bgm_volume) do |original, args, block|
      RPGrimoireSpeed.game_music_ratio(original, args, &block)
    end
  end

  def wrap(name)
    return unless Audio.respond_to?(name)
    original = Audio.method(name)
    Audio.define_singleton_method(name) { |*args, &block| yield(original, args, block) }
  end

  # Game levels are 0..100 and mkxp-z cannot amplify above that.
  def scaled(args)
    level = args.size > 1 ? args[1] : 100
    return args if args.empty? || !level.is_a?(Numeric)
    copy = args.dup
    copy[1] = (level.clamp(0, 100) * @volume / 100.0).round
    copy
  end

  def play(name, original, args, &block)
    global = name == :bgm_play && @music_ratio
    # Forget first: after a failed play the previous track must not come back.
    @looping.delete([name, args[4]])
    result = original.call(*(global || @volume == 100 ? args : scaled(args)), &block)
    if name == :bgm_play || name == :bgs_play
      kept = args.map { |a| a.is_a?(String) ? a.dup : a }
      @looping[[name, args[4]]] = [original, kept]
    end
    result
  end

  # A stopped track must stay stopped when the level changes later.
  def forget(name, args)
    return @looping.clear if name == :__reset__
    play = name.to_s.start_with?('bgm') ? :bgm_play : :bgs_play
    track = name == :bgm_stop ? args[0] : (name == :bgm_fade ? args[1] : nil)
    @looping.delete_if { |(kind, id), _| kind == play && (track.nil? || id == track) }
  end

  def music_ratio(original, args, &block)
    return original.call(*args, &block) unless args[1].nil? && args[0].is_a?(Numeric)
    @music_ratio = args[0].to_i
    original.call((@music_ratio * @volume / 100.0).round, *args.drop(1), &block)
  end

  def game_music_ratio(original, args, &block)
    args[0].nil? ? @music_ratio : original.call(*args, &block)
  end

  def change_volume(delta)
    return log('volume unavailable: this mkxp-z has no Audio.bgm_play') unless @volume
    level = (@volume + delta).clamp(0, 100)
    return if level == @volume
    @volume = level
    Audio.bgm_set_volume(@music_ratio) if @music_ratio
    @looping.each do |(name, _), (original, args)|
      next if name == :bgm_play && @music_ratio
      original.call(*scaled(args))
    end
    log("volume #{level}% of the game's own level (music and effects; an effect already " \
        'playing keeps its level; videos are not affected)')
  rescue StandardError => e
    log("volume not changed: #{e.message}")
  end

  def volume_rows
    return ['Volume unavailable', 'Cancel'] unless @volume
    ["Volume + (#{@volume}%, max 100)", 'Volume -', 'Cancel']
  end

  def edge(k, state = RPGrimoireInput.read(:pressex?, k))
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
    n = RPGrimoireInput.read(:pressex?, @hold) ? @factor : @locked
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
  # Paths in a 24-unit grid. Rasterize once per changed toolbar state.
  ICONS = [
    [[4,4,20,20],[4,20,20,4]],
    [(0..27).flat_map { |i| angle = -0.24-i*0.193; [12+9*Math.cos(angle),12+9*Math.sin(angle)] },[14,15,21,15,21,22]],
    [[2,9,6,9,11,5,11,19,6,15,2,15,2,9],[15,8,17,11,17,13,15,16],[19,4,22,9,22,15,19,20]],
    [[2,6,22,6,22,18,2,18,2,6],[6,10,6,10],[10,10,10,10],[14,10,14,10],[18,10,18,10],[6,14,6,14],[10,14,18,14]],
    [[2,4,10,12,2,20,2,4],[13,4,21,12,13,20,13,4]],
    [[2,18,17,3,21,7,6,22,2,18],[13,7,17,11],[6,2,6,8],[3,5,9,5],[19,14,19,20],[16,17,22,17]],
    [(0..32).flat_map { |i| a = (i+0.5)*Math::PI/16; r = i%4<2 ? 10 : 7.5; [12+r*Math.cos(a),12+r*Math.sin(a)] },
     (0..16).flat_map { |i| [12+3*Math.cos(i*Math::PI/8),12+3*Math.sin(i*Math::PI/8)] }]
  ].freeze

  def stroke(bitmap,path,left,top,color)
    scale = @side/30.0
    weight = [2,(scale*2).round].max
    path.each_slice(2).each_cons(2) do |(x,y),(u,v)|
      steps = [1,((x-u).abs*scale).ceil,((y-v).abs*scale).ceil].max
      (0..steps).each do |i|
        px = left + ((3+x+(u-x)*i.to_f/steps)*scale).round-weight/2
        py = top + ((3+y+(v-y)*i.to_f/steps)*scale).round-weight/2
        bitmap.fill_rect(px,py,weight,weight,color)
      end
    end
  end
  def go(page,row=0)
    @repeat = RPGrimoireNav::Repeat.new(@auto_mode,@delay)
    @page, @row, @digits = page,row,''
    @game = false if page
    @list = case page
    when :main then MAIN
    when :level then LEVEL
    when :gold then GOLD
    when :items,:weapons,:armors
      {items: $data_items,weapons: $data_weapons,armors: $data_armors}[page].to_a.compact.reject { |i| i.name.to_s.empty? }
    when :quit then [@pt ? 'Sair do jogo?' : 'Quit game?','Cancel']
    when :help then ["#{@bar} Toolbar", "#{@wand} Menu", "#{@cycle} Speed", "#{@hold} Turbo",'Insert / Delete','Cancel']
    when :settings then ["Speed #{@locked}x", "Opacity #{@opacity}","Scroll #{@auto_mode}","Delay #{@delay} ms","Keep #{@keep}",'Switches','Variables','Cancel']
    when :switches,:variables
      switches = page == :switches
      values = switches ? $game_switches : $game_variables
      names = switches ? $data_system.switches : $data_system.variables
      names.to_a.each_with_index.drop(1).map do |name,id|
        "#{id} #{name}  #{values[id]}"
      end
    when :volume then volume_rows
    else [] end
    @list = ['Cancel'] if (PAGES.include?(page) || [:switches,:variables].include?(page)) && @list.empty?
  end

  def back
    if @page == :number || @page == :custom
      go(@parent,@saved)
    elsif [:switches,:variables].include?(@page)
      go(:settings,@page == :switches ? 5 : 6)
    elsif PAGES.include?(@page)
      go(:main,PAGES.index(@page))
    else
      @open = false unless @page
      go(nil)
    end
  end

  # The reset restarts the game inside this same Ruby process. Leave no modal
  # toolbar behind, or the new game would wait for F6/Esc before running.
  def dismiss
    @open = false
    @game = @float
    go(nil)
  end

  def tool(i)
    @index = i
    case i
    when 0 then go(:quit,1)
    when 1
      if defined?(RGSSReset)
        dismiss
        raise RGSSReset
      elsif defined?(Reset)
        dismiss
        raise Reset
      else
        log('reset unavailable; use F12')
      end
    when 2 then go(:volume)
    when 3 then go(:help)
    when 4 then cycle; rate
    when 5 then go(:main)
    when 6 then go(:settings)
    end
  end

  def confirm
    return back if @list[@row] == 'Cancel'
    case @page
    when :quit then exit
    when :help then back
    when :volume
      change_volume(@row.zero? ? 10 : -10)
      go(:volume,@row)
    when :settings
      case @row
      when 0 then cycle; rate
      when 1 then @opacity = @opacity >= 240 ? 100 : @opacity+20
      when 2 then @auto_mode = {'double'=>'single','single'=>'off','off'=>'double'}[@auto_mode]
      when 3 then @delay = @delay >= 200 ? 50 : @delay+50
      when 4 then @keep = !@keep
      when 5 then return go(:switches) if $game_switches && $data_system
      when 6 then return go(:variables) if $game_variables && $data_system
      end
      go(:settings,@row)
    when :switches
      $game_switches[@row+1] = !$game_switches[@row+1]
      go(@page,@row)
    when :variables
      step_variable(@row+1,1)
      go(@page,@row)
    when :main then go(PAGES[@row])
    when :items,:weapons,:armors
      return log('no game loaded; item ignored') unless $game_party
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
  # Variables can hold text or other objects: leave those untouched.
  def step_variable(id,delta)
    value = $game_variables[id]
    return log("variable #{id} is not a number; left unchanged") unless value.is_a?(Numeric)
    $game_variables[id] = value + delta
  end

  def back_to_list
    go(@parent,@saved)
  end
  # The name when it is plain Latin text, nil otherwise. Binary and Shift_JIS
  # strings cannot be matched against a UTF-8 pattern (Encoding::CompatibilityError).
  def latin_name(name)
    text = name.to_s
    text if text.match?(/\A[ -~À-ÿ]+\z/)
  rescue EncodingError
    nil
  end

  # Joins text pieces; falls back to raw bytes when the encodings cannot mix.
  def join_text(*parts)
    parts.map(&:to_s).join
  rescue EncodingError
    parts.map { |part| part.to_s.b }.join
  end

  def grant(n)
    p = $game_party
    return log('no game loaded; cheat ignored') unless p
    case @parent
    when :level
      a = (p.respond_to?(:members) ? p.members : p.actors).first
      return unless a
      target = [a.level+n,1].max
      a.respond_to?(:change_level) ? a.change_level(target,false) : a.level = target
      name = latin_name(a.name) || 'Player'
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
      unless @side
        size = Graphics.respond_to?(:width) ? Graphics.width : 544
        @side = (size*0.06).round
        @gap = (size*0.018).round
        @left = (size-7*@side-6*@gap)/2
        @top = (Graphics.respond_to?(:height) ? Graphics.height*0.11 : 46).to_i
      end
      @float = @game = !@float if edge(:INSERT)
      @game = !@game if edge(:DELETE) && @float
    end
    if !@game
      size = Graphics.respond_to?(:width) ? Graphics.width : 544
      @side = (size*0.06).round
      @gap = (size*0.018).round
      @left = (size-7*@side-6*@gap)/2
      @top = @page ? 0 : (Graphics.respond_to?(:height) ? Graphics.height*0.11 : 46).to_i
      if RPGrimoireInput.available?(:mouse_x) && Input.const_defined?(:MOUSELEFT) && edge(:mouse,RPGrimoireInput.read(:press?,Input::MOUSELEFT))
        x,y = RPGrimoireInput.read(:mouse_x)-@left,RPGrimoireInput.read(:mouse_y)-@top
        tool(x/(@side+@gap)) if x.between?(0,size-2*@left-1) && y.between?(0,@side) && x%(@side+@gap)<@side
      end
      keys = %i[RETURN ESCAPE Z X UP DOWN LEFT RIGHT HOME END PAGEUP PAGEDOWN BACKSPACE] + (0..9).map { |i| "NUMBER_#{i}".to_sym }
      tapped = keys.select { |k| edge(k) }.first
      held = %i[UP DOWN LEFT RIGHT].find { |k| @keys[k] }
      wheel = RPGrimoireInput.read(:scroll_v).to_i
      if @repeat.auto && tapped
        @repeat.poll(tapped,true,now,false)
      elsif @page == :main && tapped == :NUMBER_6 && $game_player.respond_to?(:through=)
        $game_player.through = !$game_player.through
      elsif [:ESCAPE,:X].include?(tapped)
        @page == :message ? confirm : back
      elsif [:RETURN,:Z].include?(tapped)
        @page ? confirm : tool(@index)
      elsif @page == :variables && [:LEFT,:RIGHT].include?(tapped) && @list[@row] != 'Cancel'
        step_variable(@row+1,tapped == :LEFT ? -1 : 1)
        go(@page,@row)
      elsif @page == :custom
        @digits.chop! if tapped == :BACKSPACE
        @digits << tapped.to_s[-1] if tapped.to_s =~ /^NUMBER_\d$/ && @digits.size < 7
      else
        k = @repeat.poll(tapped || held,!!tapped,now,@page && @page != :number)
        k = wheel > 0 ? :UP : :DOWN unless wheel.zero?
        if !@page
          @index = (@index + {RIGHT:1,LEFT:-1}.fetch(k,0))%7
        elsif @page == :number
          @amount = RPGrimoireNav.quantity(@amount,k,@max)
        elsif k
          delta = {UP:-1,DOWN:1,HOME:-@list.size,END:@list.size,PAGEUP:-10,PAGEDOWN:10}[k]
          if delta
            prev = @row
            @row = RPGrimoireNav.move(@row,delta,@list.size,tapped && delta.abs == 1 && !@repeat.auto)
            go(@page,@row) if prev == @row && @repeat.auto
          end
        end
      end
    end
    paint
  end

  # Read through the runtime cache, including packed projects. Never dispose shared skins.
  def slices(b,x,y,w,h,cursor=false)
    skin = xp? ? RPG::Cache.windowskin($game_system.windowskin_name) : Cache.system('Window')
    ox,oy,side,pad = xp? ? [128,0,64,16] : [64,0,64,16]
    if cursor
      oy,side,pad = 64,32,4
    else
      b.stretch_blt(Rect.new(x+2,y+2,w-4,h-4),skin,Rect.new(0,0,ox,ox))
    end
    [0,pad,side-pad].each_with_index do |sx,i|
      [0,pad,side-pad].each_with_index do |sy,j|
        next if !cursor && i == 1 && j == 1
        src = Rect.new(ox+sx,oy+sy,i == 1 ? side-pad*2 : pad,j == 1 ? side-pad*2 : pad)
        dst = Rect.new(x+[0,pad,w-pad][i],y+[0,pad,h-pad][j],i == 1 ? w-pad*2 : pad,j == 1 ? h-pad*2 : pad)
        b.stretch_blt(dst,skin,src)
      end
    end
    true
  rescue StandardError
    false
  end

  def generic(b)
    log('generic window') unless @generic
    @generic = true
    rows = @list.map { |i| i.is_a?(String) ? i : "#{i.name}  #{owned(i)}" }
    rows = [@message] if @page == :message
    rows = [join_text(@item.name,' × ',@amount), '0 G'] if @page == :number
    rows = [@digits+'▏'] if @page == :custom
    start = [@row-9,0].max
    h = [rows.size,10].min*28+16
    y = [:message,:number].include?(@page) ? Graphics.height-h : 0
    w = @page == :message ? Graphics.width : Graphics.width*47/100
    w = Graphics.width*3/4 if [:switches,:variables].include?(@page)
    w = Graphics.width/4 if [:main,:level,:gold].include?(@page)
    unless slices(b,0,y,w,h)
      b.fill_rect(0,y,w,h,Color.new(205,215,230))
      b.fill_rect(3,y+3,w-6,h-6,Color.new(15,19,32))
    end
    rows.drop(start).take(10).each_with_index do |s,i|
      top = y+8+i*28
      if start+i == @row && ![:message,:number].include?(@page)
        b.fill_rect(7,top,w-14,28,Color.new(66,83,118)) unless slices(b,7,top,w-14,28,true)
      end
      b.draw_text(10,top,w-20,28,s,0)
    end
    b.draw_text(0,y+h-16,w,16,"▼",1) if rows.size > start+10
  end
  def paint
    return unless defined?(Sprite) && defined?(Bitmap) && Graphics.respond_to?(:height)
    toast = @expires && now < @expires
    # "toolbar": the green icon is the indicator, with a toast only while the
    # toolbar is hidden. "toast": never the icon. "both": both.
    toast = false if @mode == 'toolbar' && @open && @side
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
        @shade.bitmap.clear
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
      color = i == 4 && @rate > 1 && %w[toolbar both].include?(@mode) ? Color.new(0,240,50) : Color.new(255,255,255)
      rows.each { |path| stroke(b,path,x,y,color) }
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
    raise if ["RGSSReset","Reset"].include?(e.class.name)
    close_native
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
    @open && !@game && RPGrimoireInput.available?(:update)
  end
end
RPGrimoireSpeed.install
