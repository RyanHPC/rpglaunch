# mkxp-z resolves Audio names through its virtual file system, not absolute paths.
module RPGrimoireAudio
  MAP = {}
  File.foreach(ENV.fetch('RPGRIMOIRE_AUDIO_MAP'), encoding: 'UTF-8') do |line|
    source, target = line.chomp.split("\t", 2)
    MAP[source.downcase] = target
  end
  # Replace the singleton methods instead of prepending a module: game scripts
  # often `alias` Audio.bgm_play, and an alias of a prepended method that calls
  # `super` recurses into the game's own override until SystemStackError.
  def self.install
    [:bgm_play, :bgs_play, :me_play, :se_play].each do |method|
      next unless Audio.respond_to?(method)
      original = Audio.method(method)
      Audio.define_singleton_method(method) do |name, *args, &block|
        key = name.to_s
        mapped = nil
        # tr/sub raise ArgumentError on bytes that are not valid in the string's
        # encoding (a Shift-JIS name tagged UTF-8); leave such names untouched.
        if key.valid_encoding?
          mapped = MAP[key.tr(92.chr, '/').sub(/\A\.\//, '').downcase]
        end
        original.call(mapped || name, *args, &block)
      end
    end
  end
end
RPGrimoireAudio.install
STDERR.puts("[rpgrimoire] audio map: #{RPGrimoireAudio::MAP.size} aliases")
