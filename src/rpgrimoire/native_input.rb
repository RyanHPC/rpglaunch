# Capture bound methods once, before any script in the RGSS pack can alias Input.
module RPGrimoireInput
  METHODS = {}
  if defined?(Input)
    %i[pressex? press? trigger? update mouse_x mouse_y scroll_v text_input text_input= gets].each do |key|
      METHODS[key] = Input.method(key) if Input.respond_to?(key)
    end
  end
  METHODS.freeze

  def self.available?(key)
    METHODS.key?(key)
  end

  def self.read(key, *args)
    METHODS[key]&.call(*args)
  end
end
