# mkxp-z resolves Audio names through its virtual file system, not absolute paths.
module RPGLaunchAudio
  MAP = {}
  File.foreach(ENV.fetch('RPGL_AUDIO_MAP'), encoding: 'UTF-8') do |line|
    source, target = line.chomp.split("\t", 2)
    MAP[source.downcase] = target
  end
  [:bgm_play, :bgs_play, :me_play, :se_play].each do |method|
    next unless Audio.respond_to?(method)
    define_method(method) do |name, *args|
      key = name.to_s
      mapped = nil
      # tr/sub raise ArgumentError on bytes that are not valid in the string's
      # encoding (a Shift-JIS name tagged UTF-8); leave such names untouched.
      if key.valid_encoding?
        mapped = MAP[key.tr(92.chr, '/').sub(/\A\.\//, '').downcase]
      end
      super(mapped || name, *args)
    end
  end
end
Audio.singleton_class.prepend(RPGLaunchAudio)
STDERR.puts("[rpgl] audio map: #{RPGLaunchAudio::MAP.size} aliases")
