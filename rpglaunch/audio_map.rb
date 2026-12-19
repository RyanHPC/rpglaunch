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
      key = name.to_s.tr(92.chr, '/').sub(/\A\.\//, '')
      mapped = MAP[key.downcase] if key.valid_encoding?
      super(mapped || name, *args)
    end
  end
end
Audio.singleton_class.prepend(RPGLaunchAudio)
STDERR.puts("[rpgl] audio map: #{RPGLaunchAudio::MAP.size} aliases")
