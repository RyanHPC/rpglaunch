# mkxp-z preload; no dependency on the game's Scene classes.
module RPGLaunchSpeed
  def self.log(message)
    STDERR.puts("[rpgl-speed] #{message}")
  rescue StandardError
    nil
  end

  def self.install
    spec = ENV['RPGL_SPEED'].to_s
    match = /\Av1:(F[789]|F1[01]|Tab):(F[789]|F1[01]|Tab):([234])x:([01])\z/.match(spec)
    return log('invalid v1 configuration') unless match
    return log('Input.pressex? unavailable') unless Input.respond_to?(:pressex?)
    @cycle, @hold = match[1].upcase.to_sym, match[2].upcase.to_sym
    @factor, @hud = match[3].to_i, match[4] == '1'
    @locked = 1
    Graphics.singleton_class.prepend(Frame)
    log(spec)
  rescue StandardError => e
    log(e.message)
  end

  def self.display(rate)
    return unless @hud
    if rate == 1
      @sprite.visible = false if @sprite && !@sprite.disposed?
      return
    end
    if !@sprite || @sprite.disposed?
      @sprite = Sprite.new
      @sprite.z = 99999
      @sprite.x = @sprite.y = 8
      @sprite.bitmap = Bitmap.new(68, 32)
    end
    image = @sprite.bitmap
    image.clear
    image.fill_rect(0, 0, 68, 32, Color.new(15, 12, 32, 210))
    image.draw_text(0, 0, 68, 32, "#{rate}x", 1)
    @sprite.visible = true
  rescue StandardError => e
    @hud = false
    log("HUD: #{e.message}")
  end

  def self.tick
    return if @disabled
    pressed = Input.pressex?(@cycle)
    @locked = @locked % 4 + 1 if pressed && !@down
    @down = pressed
    rate = Input.pressex?(@hold) ? @factor : @locked
    current = Graphics.frame_rate
    @base = current if current != @written
    return if @rate == rate && current == @written && !(@sprite && @sprite.disposed? && rate > 1 && @hud)
    target = @base * rate
    Graphics.frame_rate = target if target != current
    @written = Graphics.frame_rate
    @rate = rate
    display(rate)
    log("#{rate}x target=#{target} fps=#{@written}")
  rescue StandardError => e
    @disabled = true
    log("disabled: #{e.message}")
    begin
      Graphics.frame_rate = @base if @base && Graphics.frame_rate == @written
      display(1)
    rescue StandardError => recovery
      log(recovery.message)
    end
  end

  module Frame
    def update(*args)
      result = super
      RPGLaunchSpeed.tick
      result
    end
  end
end
RPGLaunchSpeed.install
