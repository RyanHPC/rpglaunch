# XP, VX and VX Ace. mkxp-z inflates the script pack before preload.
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
      toggle_fullscreen if Input.trigger?(defined?(Input::F5) ? Input::F5 : :F5)
      toggle_ratio if Input.trigger?(defined?(Input::F6) ? Input::F6 : :F6) && !fullscreen
    end
  end
end
RPG_END

  def self.inspect_pack(pack)
    log('preload RGSS Win32 compatibility')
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
      next if src =~ /^\s*(?:rgss_main\b|class\s+(?:Scene_|Game_)|module\s+DataManager\b|\$scene\s*=)/
      if ENV['RPGL_ZEUS'] != '0' && src =~ /zeus_fullscreen_update/i && src.include?('CreateWindowEx') &&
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
      when 'gettickcount', 'timegettime'
        Process.clock_gettime(Process::CLOCK_MONOTONIC, :millisecond) & 0xffffffff
      when 'getasynckeystate', 'getkeystate'
        Input.pressex?(a[0]) ? -32768 : 0
      when 'getkeyboardstate'
        return 0 unless a[0].is_a?(String) && a[0].bytesize >= 256
        256.times { |k| a[0].setbyte(k, Input.pressex?(k) ? 128 : 0) }
        1
      when 'getsystemmetrics'
        return Graphics.display_width if a[0] == 0 && Graphics.respond_to?(:display_width)
        return Graphics.display_height if a[0] == 1 && Graphics.respond_to?(:display_height)
        raise 'Unsupported user32!GetSystemMetrics index or missing display dimensions'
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

  SYSTEM = %w[kernel32 user32 gdi32 winmm shell32 advapi32 ole32 comdlg32
              ws2_32 shlwapi ntdll imm32 wininet].freeze
  SAFE = {
    'user32' => %w[getasynckeystate getkeystate getkeyboardstate getsystemmetrics
                   getclientrect findwindow findwindowa],
    'kernel32' => %w[gettickcount], 'winmm' => %w[timegettime]
  }.freeze

  module Factory
    def new(*args, &block)
      dll, fn = args.first(2).map { |arg| arg.to_s.downcase }
      base = dll.tr(92.chr, '/').split('/').last.to_s.sub(/\.dll\z/, '')
      unless SYSTEM.include?(base) || dll.end_with?('.dll') || base =~ /\Afmod(?:ex)?(?:64)?\z/
        return super(*args, &block) if defined?(super) && !RPGLaunchCompat::MISSING
      end
      unless SAFE.fetch(base, []).include?(fn)
        reason = base == 'advapi32' && fn.start_with?('reg') ? 'Windows registry' : 'no safe RGSS equivalent'
        RPGLaunchCompat.log("unsupported #{dll}!#{fn}: #{reason}")
        raise RuntimeError, "Failed loading #{dll}!#{fn}: #{reason}"
      end
      RPGLaunchCompat.log("#{dll}!#{fn} -> RGSS")
      obj = Function.new(fn)
      block ? block.call(obj) : obj
    end
  end
  MISSING = !defined?(::Win32API)
end
RPGLaunchCompat.inspect_pack($RGSS_SCRIPTS)
Win32API = Class.new if RPGLaunchCompat::MISSING
unless Win32API.singleton_class.ancestors.include?(RPGLaunchCompat::Factory)
  Win32API.singleton_class.prepend(RPGLaunchCompat::Factory)
end
