require File.expand_path('../native_input.rb', __FILE__)
# XP, VX and VX Ace. mkxp-z inflates the script pack before preload.
unless defined?(RPGrimoireCompat::PRELOAD_LOADED)

module RPGrimoireCompat
  @ruby_seen ||= {}
  @ruby_lock ||= Mutex.new

  def self.used(name)
    @ruby_lock.synchronize do
      return if @ruby_seen[name]
      @ruby_seen[name] = true
    end
    log("Ruby shim: #{name}")
  rescue IOError, SystemCallError
    nil
  end
end

# RGSS1 games were written for Ruby 1.8; restore methods removed in newer Rubies.
class Array
  # Number of non-nil elements (removed in Ruby 1.9).
  def nitems
    RPGrimoireCompat.used('Array#nitems')
    count { |item| !item.nil? }
  end unless method_defined?(:nitems) || private_method_defined?(:nitems)

  def choice
    RPGrimoireCompat.used('Array#choice')
    sample
  end unless method_defined?(:choice) || private_method_defined?(:choice)
end

class Object
  # Ruby 1.8 returned the class (removed in 1.9). Scripts such as Equipment Multislots
  # still call it; keep the old result instead of raising NoMethodError.
  def type
    RPGrimoireCompat.used('Object#type')
    self.class
  end unless method_defined?(:type) || private_method_defined?(:type)
end

# Ruby 3 removed NIL/TRUE/FALSE (RGSS3 games were written for Ruby 1.9).
{NIL: nil, TRUE: true, FALSE: false}.each do |name, value|
  Object.const_set(name, value) unless Object.const_defined?(name, false)
end

class Hash
  # Value-to-key lookup (Hash#index was removed in Ruby 3.0; Array#index is untouched).
  def index(value)
    RPGrimoireCompat.used('Hash#index')
    key(value)
  end unless method_defined?(:index) || private_method_defined?(:index)
end

class << File
  def exists?(path)
    RPGrimoireCompat.used('File.exists?')
    exist?(path)
  end unless method_defined?(:exists?) || private_method_defined?(:exists?)
end

class << Dir
  def exists?(path)
    RPGrimoireCompat.used('Dir.exists?')
    exist?(path)
  end unless method_defined?(:exists?) || private_method_defined?(:exists?)
end
module RPGrimoireCompat
  def self.log(text)
    STDERR.puts('[rpgrimoire] ' + text)
  end

  log("runtime: #{RUBY_DESCRIPTION}")

  FULLSCREEN = <<'RPG_END'
class << Graphics
  def fullscreen?; fullscreen; end
  def fullscreen_mode; self.fullscreen = true; end
  def windowed_mode; self.fullscreen = false; end
  def toggle_fullscreen; self.fullscreen = !fullscreen; end
  def ratio; scale; end
  def ratio=(value); self.scale = value.to_f.clamp(0.5, 2.0); end
  def toggle_ratio; self.ratio = (ratio >= 2 ? 1 : 2); end
  unless method_defined?(:rpgrimoire_update)
    alias rpgrimoire_update update
    def update
      rpgrimoire_update
      toggle_fullscreen if RPGrimoireInput.read(:trigger?, defined?(Input::F5) ? Input::F5 : :F5)
      toggle_ratio if !(defined?(RPGrimoireSpeed) && RPGrimoireSpeed.uses_key?(:F6)) && RPGrimoireInput.read(:trigger?, defined?(Input::F6) ? Input::F6 : :F6) && !fullscreen
    end
  end
end
RPG_END

  FMOD_POSITIONS = <<'RPG_END'
module FMod
  def self.bgm_position
    Audio.bgm_pos.to_f
  rescue
    0.0
  end
  def self.bgs_position
    Audio.bgs_pos.to_f
  rescue
    0.0
  end
end
RPG_END

  FMOD_NAME = /\Afmod(?:\s*ex)?(?:\s+(?:library|audio))?\z/i
  FMOD_AUDIO = /\A(?:fmod(?:\s*ex)?\s+audio|audio\s+fmod(?:\s*ex)?)\z/i

  def self.section(row)
    return '' unless row.is_a?(Array) && row[3].is_a?(String)
    row[3].b.gsub(/^=begin(?=\s).*?^=end(?=\s|\z)[^\n]*/m, '')
            .gsub(/^[ \t]*#.*$/, '')
  end

  def self.fmod_library?(name, s)
    name =~ FMOD_NAME && s.include?('Win32API') &&
      s =~ /fmodex(?:64)?\.dll/i && s =~ /LoadLibrary/i && s =~ /(?:FMOD_)?System_Create/i
  end

  # Reading a data file with an explicit read-only mode (e.g. FMOD loop times) is harmless.
  FILE_READ = /\bFile\s*\.\s*open\s*\(\s*[^,\n()]+,\s*(?:"rb?"|'rb?')\s*\)/

  # First construct that makes a section look like game code, or nil.
  def self.mixed_why(s, fmod)
    s = s.gsub(FILE_READ, 'File_read_only')
    if fmod
      return $& if s =~ /\bmodule\s+(?!(?:::)?(?:Audio|Kernel|(?i:FMod(?:Ex)?))\b(?!\s*::))/
      return $& if s =~ /^class\s+(?!\s*<<)|\b(?:rgss_main|require|require_relative|eval|load_module)\b/
      return $& if s =~ /\bFile\s*\.\s*(?:open|write|delete)\b/
    else
      return $& if s =~ /^\s*(?:class\s+(?!<<)|module\s+(?!(?:::)?(?:Audio|Kernel|FmodEx)\b)|rgss_main\b|\$scene\s*=|require\b|eval\b)/
    end
    return $& if s =~ /(?:\b(?:Scene_|Game_|DataManager|Graphics\.update|load_data\b|save_data\b)|\$game_|\$scene|\bFile\.(?:open|write|delete))/
    nil
  end

  def self.mixed?(s, fmod)
    !mixed_why(s, fmod).nil?
  end

  # Check consumers only after all replaced sections are empty.
  def self.restore_positions(pack, index)
    return unless index
    needed = pack.any? do |row|
      section(row).each_line.any? do |line|
        line.gsub(/'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|#.*/) do |token|
          token.start_with?('#') ? '' : token
        end =~ /\bFMod\b/
      end
    end
    return unless needed
    pack[index][3] = FMOD_POSITIONS.dup
    log("##{index} FMod positions -> Audio.bgm_pos/bgs_pos")
  end

  # Match the decoded sections, not DLLs left over in the project directory.
  # Advisory only: the embedded Ruby may not ship Ripper. Never eval game text.
  LOOP_ASSIGN = /^[ \t]*(?:Audio::)?LOOP_TABLE[ \t]*=(?!=|>)/
  LOOP_SPACE = /\G(?:\s|#[^\n]*)*/
  LOOP_ENTRY = /\G(["'])([^"'\\#\x00-\x1f]+)\1\s*=>\s*\[\s*(-?\d{1,12})\s*,\s*(-?\d{1,12})\s*\]/

  def self.loop_entries(source, offset)
    pos = LOOP_SPACE.match(source, offset).end(0)
    return unless source.getbyte(pos) == 123 # {
    entries = []
    pos += 1
    loop do
      pos = LOOP_SPACE.match(source, pos).end(0)
      return entries if source.getbyte(pos) == 125 # }
      entry = LOOP_ENTRY.match(source, pos)
      return unless entry
      entries << entry.captures.drop(1)
      pos = LOOP_SPACE.match(source, entry.end(0)).end(0)
      return entries if source.getbyte(pos) == 125
      return unless source.getbyte(pos) == 44 # ,
      pos += 1
    end
  end

  def self.report_loops(source, index)
    return unless source.include?('LOOP_TABLE')
    @loop_seen ||= {}
    items = []
    source.scan(LOOP_ASSIGN) do
      entries = loop_entries(source, Regexp.last_match.end(0))
      unless entries
        items << 'unrecognized expression'
        next
      end
      entries.each do |name, first, last|
        key = [name, first, last]
        next if @loop_seen[key]
        @loop_seen[key] = true
        items << "#{name.dump}=[#{first},#{last}]"
      end
    end
    items << 'no literal assignment' unless LOOP_ASSIGN.match?(source)
    return if items.empty?
    log("##{index} LOOP_TABLE FMOD discarded (tags not verified): #{items.uniq.join(', ')}")
  rescue StandardError => e
    log("##{index} LOOP_TABLE: inconclusive read (#{e.class})")
  end

  # Only whole top-level nodes. MRI offsets are byte columns, not characters.
  def self.audio_nodes(text)
    root = RubyVM::AbstractSyntaxTree.parse(text).children.last
    return [] unless root
    root.type == :BLOCK ? root.children : [root]
  end

  def self.audio_ranges(text)
    offsets = [0]
    text.each_line { |line| offsets << offsets.last + line.bytesize }
    audio_nodes(text).filter_map do |node|
      next unless node.type == :MODULE
      first = offsets.fetch(node.first_lineno - 1) + node.first_column
      last = offsets.fetch(node.last_lineno - 1) + node.last_column
      block = text.byteslice(first...last)
      next unless block.match?(/\Amodule\s+(?:::)?(FModEx|FMod|Audio)\b(?!\s*::)/i)
      name = block[/\Amodule\s+(?:::)?(\w+)/, 1].downcase
      code = section([nil, nil, nil, block])
      kind = case name
             when 'fmodex'
               :library if code =~ /Win32API\s*\.\s*new\s*\(?\s*['"]kernel32(?:\.dll)?['"]\s*,\s*['"]LoadLibrary[AW]?['"]/i &&
                           code =~ /['"]fmodex(?:64)?\.dll['"]/i && code =~ /\b(?:FMOD_)?System_Create\b/i
             when 'fmod'
               :bridge if code =~ /\bFModEx\b/i
             when 'audio'
               :wrapper if code =~ /\bFMod(?:Ex)?\b/i && code =~ /\bbgm_play\b/
             end
      next unless kind
      raise ArgumentError, 'mixed content inside module' if code =~ /\b(?:Game_|Scene_|DataManager|rgss_main|require|eval|load_module)|\$game_|\bFile\s*\.\s*(?:write|delete)\b/
      [kind, first...last, code]
    end
  end

  def self.plan_audio(pack, linked)
    @audio_notes = {}
    rows = pack.each_index.select { |i| section(pack[i]) =~ /\bfmodex(?:64)?\.dll\b/i && section(pack[i]) =~ /LoadLibrary/i }
    return if rows.empty? || linked
    if ENV['RPGRIMOIRE_FMOD_FALLBACK'] != '1' || !defined?(Audio) || !Audio.respond_to?(:bgm_play)
      return log('FMOD: check RPGRIMOIRE_FMOD_FALLBACK=1 and Audio.bgm_play')
    end
    # Leave established, unmixed layouts on the original path.
    candidates = pack.each_index.select do |i|
      s = section(pack[i])
      rows.include?(i) || (s =~ /\bFMod(?:Ex)?\b/i && s =~ /\bmodule\s+(?:::)?(?:Audio|FMod)\b/i)
    end
    return if candidates.all? do |i|
      s = section(pack[i])
      name = pack[i][1].to_s.b.strip
      !mixed?(s, true) && (rows.include?(i) ? fmod_library?(name, s) : name =~ FMOD_AUDIO)
    end
    pending = {}
    kinds = []
    candidates.each do |i|
      original = pack[i][3]
      text = original.b
      ranges = audio_ranges(original)
      ranges.each do |kind, range, code|
        kinds << kind
        text[range] = text[range].gsub(/[^\r\n]/, ' ')
      end
      raise ArgumentError, "##{i}: bounds or FMOD dependency" if ranges.empty? || section([0, '', nil, text]) =~ /\bFMod(?:Ex)?\b|\bAudio\s*\.\s*update\b/i
      text.force_encoding(original.encoding)
      audio_nodes(text)
      pending[i] = [text, ranges]
    end
    raise ArgumentError, 'ambiguous library signature' unless kinds.count(:library) == 1
    pack.each_with_index do |row, i|
      next if pending.key?(i)
      raise ArgumentError, "consumer in ##{i}" if section(row) =~ /\bFMod(?:Ex)?\b/i
    end
    pending.each do |i, (text, ranges)|
      ranges.each { |_, _, code| report_loops(code, i) }
      pack[i][3] = text
      log("##{i} #{pack[i][1].to_s.dump}: FMOD -> native Audio; #{ranges.map(&:first).join(', ')}; remainder preserved")
    end
    pending.keys
  rescue StandardError, SyntaxError, SystemStackError => e
    why = e.is_a?(ArgumentError) ? e.message.dump : e.class.to_s
    rows.each do |i|
      line = pack[i][3].b.lines.find_index { |s| s =~ /LoadLibrary/i }
      @audio_notes[i] = "FMOD ##{i} #{pack[i][1].to_s.dump}:#{line.to_i + 1}: #{why}; review modules and consumers; use a loose copy for diagnostics"
      log(@audio_notes[i])
    end
    # A refusal keeps the previous behaviour: the original path still handles what it handled before.
    []
  end

  def self.linker(pack)
    @linker_error = nil
    return unless ENV['RPGRIMOIRE_FMOD_FALLBACK'] == '1' && defined?(Audio) && Audio.respond_to?(:bgm_play)
    mode = ENV.fetch('RPGRIMOIRE_LINKER', 'auto')
    src = pack.map { |row| section(row) }
    links = src.each_index.select { |i| src[i] =~ /RGSSLinker_Initialize/i }
    return if links.empty?
    # A linked pack is handled atomically, even on refusal or opt-out.
    return :linked if mode == 'off'
    uses = src.each_index.select { |i| src[i] =~ /\bInit_FmodEx\b/i }
    audio = src.each_index.select { |i| src[i] =~ /\bmodule\s+(?:::)?Audio\b/ && src[i] =~ /\bFmodEx\b/i && src[i].include?('bgm_play') }
    libraries = (audio - links - uses).select do |i|
      name = pack[i][1].to_s.b.strip
      name =~ FMOD_AUDIO && fmod_library?(name, src[i]) &&
        src[i] =~ /\bmodule\s+(?:::)?FModEx\b/i && src[i] =~ /\bmodule\s+(?:::)?FMod\b/i
    end
    wrappers = audio - libraries
    group = (links + uses + audio).uniq.sort
    reason = 'unrecognized structure'
    ok = links.one? && uses.one? && wrappers.one? && links.first < uses.first && !wrappers.include?(links.first)
    ok &&= libraries.empty? || (libraries.one? && uses == wrappers)
    if ok
      l, f = src[links.first], src[uses.first]
      ok &&= l =~ /RGSS Linker\.dll/i && l.include?('Win32API') && f =~ /RGSS FmodEx\.dll/i
      if mode == 'auto'
        ok &&= l =~ /module\s+Kernel\b/ && l.include?('GetPrivateProfileString') && l =~ /def\s+(?:self\.)?load_module\b/
        ok &&= f =~ /Kernel\s*\.\s*load_module\s*\(?\s*['"]RGSS FmodEx\.dll['"]\s*,\s*['"]Init_FmodEx['"]/i
        ok &&= f =~ /FmodEx\s*\.\s*init\s*\(\s*32\s*\)/i && uses == wrappers
        ok &&= pack[links.first][1].to_s.b.strip =~ /\ARGSS[ _-]*Linker\z/i
        ok &&= pack[uses.first][1].to_s.b.strip =~ /\A(?:RGSS[ _-]*)?(?:Audio|FmodEx)(?:[ ()_-]+(?:FmodEx|Audio)\)?)?\z/i
      else
        ok &&= mode == group.join(',')
      end
    end
    src.each_with_index do |s, i|
      mixed = mixed?(s, libraries.include?(i))
      extra = s =~ /\b(?:FmodEx|RGSS_Linker|load_module)\b/i
      if group.include?(i) ? (mixed || s.scan(/\bload_module\s*\(?\s*['"]/).size > (uses.include?(i) ? 1 : 0)) : extra
        ok = false
        reason = "mixed section or additional reference in ##{i} #{pack[i][1].inspect}"
        break
      end
    end
    unless ok
      @linker_error = "#{reason}; review mkxp.linker and #{ENV['RPGRIMOIRE_DIAG']} --show #{group.join(' ')}"
      log(@linker_error)
      return :linked
    end
    group.each do |i|
      log("##{i} #{pack[i][1].inspect} Linker/FmodEx -> native Audio; no FMOD API")
      report_loops(src[i], i)
      pack[i][3] = ''
    end
    restore_positions(pack, libraries.first)
    :linked
  end

  def self.failure(dll, fn, reason, place)
    if fn.to_s.downcase.start_with?('loadlibrary') && @audio_notes
      index = place.to_s[/\b(\d+):/, 1]
      note = @audio_notes[index.to_i] if index
      reason = "#{reason}; #{note}" if note
    end
    hint = @linker_error if dll.include?('linker') || fn.include?('privateprofilestring')
    detail = "Failed loading #{dll}!#{fn} at #{place}: #{hint || reason + '; ' + ENV.fetch('RPGRIMOIRE_DIAG', './rpgrimoire diagnose')}"
    log('unsupported ' + detail)
    raise RuntimeError, detail
  end

  RULES = ENV.fetch('RPGRIMOIRE_RULES', '').lines.map { |x| x.chomp.split('=', 2) }.to_h
  class Constant
    def initialize(value); @value = value; end
    def call(*); @value; end
    alias Call call
  end

  def self.inspect_pack(pack)
    log('preload RGSS Win32 compatibility')
    return log('no decoded scripts') unless pack.is_a?(Array)
    linked = linker(pack) == :linked
    planned = plan_audio(pack, linked) || []
    fmod = nil
    pack.each_with_index do |row, i|
      next if planned.include?(i)
      next unless row.is_a?(Array) && row[3].is_a?(String)
      src = row[3].dup.force_encoding('ASCII-8BIT')
      name = row[1].to_s.dup.force_encoding('ASCII-8BIT').strip
      next unless src.include?('Win32API')
      label = "##{i} #{name.inspect}"
      src.scan(/Win32API\s*\.\s*new\s*\(?\s*['"]([\w. -]+)['"]\s*,\s*['"]([\w@]+)['"]/).uniq.each do |dll, fn|
        log("#{label}: #{dll}!#{fn}")
      end
      code = section(row)
      next if code =~ /^\s*(?:rgss_main\b|class\s+(?:Scene_|Game_)|module\s+DataManager\b|\$scene\s*=)/
      if ENV['RPGRIMOIRE_ZEUS'] != '0' && src =~ /zeus_fullscreen_update/i && src.include?('CreateWindowEx') &&
         src.include?('Graphics.load_fullscreen_settings') &&
         src =~ /Graphics\.load_fullscreen_settings\s*\z/ &&
         Graphics.respond_to?(:fullscreen=) && Graphics.respond_to?(:scale=)
        row[3] = FULLSCREEN.dup
        log("#{label}: Zeus -> Graphics (F5/F6)")
      elsif !linked && ENV['RPGRIMOIRE_FMOD_FALLBACK'] == '1' && defined?(Audio) &&
            Audio.respond_to?(:bgm_play) && fmod_library?(name, code) && !mixed?(code, true)
        report_loops(code, i)
        row[3] = ''
        fmod ||= i
        log("#{label}: FMOD -> RGSS Audio; extended features unavailable")
      elsif !linked && fmod_library?(name, code) && (why = mixed_why(code, true))
        log("#{label}: FMOD not replaced: mixed section (#{why.to_s.strip[0, 60].dump})")
      end
    end
    return unless fmod
    # Some distributions put the Audio override in a separate section.
    pack.each_with_index do |row, i|
      next unless row.is_a?(Array) && row[3].is_a?(String)
      next unless row[1].to_s.b.strip =~ FMOD_AUDIO
      s = section(row)
      next unless s =~ /module\s+Audio\b/ && s =~ /\bFMod(?:Ex)?\b/i && s.include?('bgm_play')
      next if mixed?(s, true)
      report_loops(s, i)
      row[3] = ''
      log('FMOD Audio override -> RGSS Audio')
    end
    restore_positions(pack, fmod)
  end

  class Function
    def initialize(fn); @fn = fn; end
    def call(*a)
      case @fn
      when 'gettickcount', 'timegettime'
        Process.clock_gettime(Process::CLOCK_MONOTONIC, :millisecond) & 0xffffffff
      when 'getasynckeystate', 'getkeystate'
        RPGrimoireInput.read(:pressex?, a[0]) ? -32768 : 0
      when 'getkeyboardstate'
        return 0 unless a[0].is_a?(String) && a[0].bytesize >= 256
        if a[0].frozen?
          RPGrimoireCompat.used("user32!#{@fn}: frozen buffer; returning 0")
          return 0
        end
        256.times { |k| a[0].setbyte(k, RPGrimoireInput.read(:pressex?, k) ? 128 : 0) }
        1
      when 'getsystemmetrics'
        return Graphics.display_width if a[0] == 0 && Graphics.respond_to?(:display_width)
        return Graphics.display_height if a[0] == 1 && Graphics.respond_to?(:display_height)
        raise 'Unsupported user32!GetSystemMetrics index or missing display dimensions'
      when 'getcursorpos', 'screentoclient'
        # Opt-in for scripts that immediately translate screen to client coordinates.
        point = a.last
        return 0 unless point.is_a?(String) && !point.frozen? && point.bytesize >= 8
        return 1 if @fn == 'screentoclient'
        xy = [RPGrimoireInput.read(:mouse_x), RPGrimoireInput.read(:mouse_y)].pack('l<2')
        8.times { |i| point.setbyte(i, xy.getbyte(i)) }
        1
      when 'getclientrect'
        return 0 unless a[1].is_a?(String) && a[1].bytesize >= 16
        if a[1].frozen?
          RPGrimoireCompat.used("user32!#{@fn}: frozen buffer; returning 0")
          return 0
        end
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
      rule = RULES[base + '!' + fn]
      if rule && rule != 'fail' && !SYSTEM.include?(base) && !%w[rgss linker fmodex].any? { |w| base.include?(w) }
        RPGrimoireCompat.log("explicit stub #{base}!#{fn}=#{rule} at #{caller(1, 1).first}")
        obj = Constant.new(Integer(rule))
        return block ? block.call(obj) : obj
      end
      unless rule || SYSTEM.include?(base) || dll.end_with?('.dll') || base =~ /\Afmod(?:ex)?(?:64)?\z/
        return super(*args, &block) if defined?(super) && !RPGrimoireCompat::MISSING
      end
      mouse = base == 'user32' && ENV['RPGRIMOIRE_MOUSE'] == 'client' &&
              %w[getcursorpos screentoclient].include?(fn) && defined?(Input) &&
              RPGrimoireInput.available?(:mouse_x) && RPGrimoireInput.available?(:mouse_y)
      if rule || !(mouse || SAFE.fetch(base, []).include?(fn))
        reason = base == 'advapi32' && fn.start_with?('reg') ? 'Windows registry' : 'no safe RGSS equivalent'
        reason = 'mkxp.functions rule' if rule
        reason = 'Windows process memory access not emulated' if fn.include?('processmemory')
        reason = 'global coordinates unavailable; consider mkxp.mouse=client' if %w[getcursorpos screentoclient].include?(fn)
        reason = 'video or MCI: check codec and Graphics.play_movie' if fn.start_with?('mcisend')
        place = caller(1, 24).find { |line| line =~ /\A\d{3,}:.+:\d+/ } || caller(1, 1).first
        RPGrimoireCompat.failure(dll, fn, reason, place)
      end
      RPGrimoireCompat.log("#{dll}!#{fn} -> RGSS")
      obj = Function.new(fn)
      block ? block.call(obj) : obj
    end
  end
  MISSING = !defined?(::Win32API)
end
RPGrimoireCompat.inspect_pack($RGSS_SCRIPTS)
Win32API = Class.new if RPGrimoireCompat::MISSING
unless Win32API.singleton_class.ancestors.include?(RPGrimoireCompat::Factory)
  Win32API.singleton_class.prepend(RPGrimoireCompat::Factory)
end
RPGrimoireCompat.const_set(:PRELOAD_LOADED, true)
end
