# VX Ace only. mkxp-z inflates the script pack before preload.
module RPGLaunchCompat
  def self.log(text)
    STDERR.puts('[rpgl] ' + text)
  end

  FULLSCREEN = <<'RPG_END'
class << Graphics
  def fullscreen?; fullscreen; end
  def fullscreen_mode; self.fullscreen = true; end
  def windowed_mode; self.fullscreen = false; end
  def toggle_fullscreen; self.fullscreen = !fullscreen; end
  def ratio; scale; end
  def ratio=(value); self.scale = value.to_f.clamp(0.5, 2.0); end
  def toggle_ratio; self.ratio = (ratio >= 2 ? 1 : 2); end
  unless method_defined?(:rpgl_update)
    alias rpgl_update update
    def update
      rpgl_update
      toggle_fullscreen if Input.trigger?(:F5)
      toggle_ratio if Input.trigger?(:F6) && !fullscreen
    end
  end
end
RPG_END

  def self.inspect_pack(pack)
    log('preload VX Ace')
    return log('no decoded scripts') unless pack.is_a?(Array)
    fmod = false
    pack.each_with_index do |row, i|
      next unless row.is_a?(Array) && row[3].is_a?(String)
      src = row[3].dup.force_encoding('ASCII-8BIT')
      name = row[1].to_s.dup.force_encoding('ASCII-8BIT').strip
      next unless src.include?('Win32API')
      label = "##{i} #{name.inspect}"
      src.scan(/Win32API\s*\.\s*new\s*\(?\s*['"]([\w. -]+)['"]\s*,\s*['"]([\w@]+)['"]/).uniq.each do |dll, fn|
        log("#{label}: #{dll}!#{fn}")
      end
      next if src =~ /^\s*(?:rgss_main\b|class\s+Scene_Title\b|module\s+DataManager\b)/
      if src =~ /zeus_fullscreen_update/i && src.include?('CreateWindowEx') &&
         src.include?('Graphics.load_fullscreen_settings') &&
         src =~ /Graphics\.load_fullscreen_settings\s*\z/ &&
         Graphics.respond_to?(:fullscreen=) && Graphics.respond_to?(:scale=)
        row[3] = FULLSCREEN.dup
        log("#{label}: Zeus -> Graphics (F5/F6)")
      elsif ENV['RPGL_FMOD_FALLBACK'] == '1' &&
            name =~ /\Afmod(?:ex)?(?:\s+(?:library|audio))?\z/i &&
            src =~ /fmodex(?:64)?\.dll/i && src =~ /LoadLibrary/i &&
            src =~ /(?:FMOD_)?System_Create/i && Audio.respond_to?(:bgm_play)
        row[3] = ''
        fmod = true
        log("#{label}: FMOD -> RGSS Audio; extended features unavailable")
      end
    end
    return unless fmod
    # Some distributions put the Audio override in a separate section.
    pack.each do |row|
      next unless row.is_a?(Array) && row[3].is_a?(String)
      next unless row[1].to_s.b.strip =~ /\A(?:fmod(?:ex)? audio|audio fmod(?:ex)?)\z/i
      s = row[3].b
      next unless s =~ /module\s+Audio\b/ && s =~ /\bFMod(?:Ex)?\b/i && s.include?('bgm_play')
      next if s =~ /rgss_main|class\s+(?:Scene_|Game_)|module\s+DataManager/
      row[3] = ''
      log('FMOD Audio override -> RGSS Audio')
    end
  end

  class Function
    def initialize(fn); @fn = fn; end
    def call(*a)
      case @fn
      when 'getasynckeystate', 'getkeystate'
        Input.pressex?(a[0]) ? -32768 : 0
      when 'getkeyboardstate'
        return 0 unless a[0].is_a?(String) && a[0].bytesize >= 256
        256.times { |k| a[0].setbyte(k, Input.pressex?(k) ? 128 : 0) }
        1
      when 'getsystemmetrics'
        return Graphics.display_width if a[0] == 0
        return Graphics.display_height if a[0] == 1
        raise 'Unsupported user32!GetSystemMetrics index; try Wine'
      when 'getclientrect'
        return 0 unless a[1].is_a?(String) && a[1].bytesize >= 16
        bytes = [0, 0, Graphics.width, Graphics.height].pack('l<4')
        16.times { |i| a[1].setbyte(i, bytes.getbyte(i)) }
        1
      when 'findwindow', 'findwindowa'
        a[0].to_s == 'RGSS Player' ? 1 : 0
      end
    end
    alias Call call
  end

  module Factory
    def new(*args, &block)
      begin
        return super(*args, &block)
      rescue RuntimeError => e
        raise unless e.message =~ /Failed loading/i
        dll, fn = args.first(2).map { |arg| arg.to_s.downcase }
        allowed = %w[getasynckeystate getkeystate getkeyboardstate getsystemmetrics getclientrect findwindow findwindowa]
        unless ['user32', 'user32.dll'].include?(dll) && allowed.include?(fn)
          RPGLaunchCompat.log("unsupported #{dll}!#{fn}; try Wine")
          raise
        end
        obj = RPGLaunchCompat::Function.new(fn)
        block ? block.call(obj) : obj
      end
    end
  end
end
RPGLaunchCompat.inspect_pack($RGSS_SCRIPTS)
if defined?(Win32API) && !Win32API.singleton_class.ancestors.include?(RPGLaunchCompat::Factory)
  Win32API.singleton_class.prepend(RPGLaunchCompat::Factory)
end
