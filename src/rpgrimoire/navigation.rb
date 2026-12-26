module RPGrimoireNav
  def self.interval(seconds)
    [0.035, 0.16 / (1 + seconds * 1.5)].max
  end

  def self.quantity(value, key, limit)
    (value + {RIGHT: 1, LEFT: -1, UP: 10, DOWN: -10}.fetch(key, 0)).clamp(1,limit)
  end

  def self.move(row, delta, size, tap)
    return 0 if size < 2
    tap ? (row + delta) % size : (row + delta).clamp(0,size-1)
  end

  class Repeat
    attr_reader :auto
    def initialize(mode='double', speed=100)
      @mode, @delay = mode, speed.to_f/1000
    end
    def poll(key, tapped, time, list)
      if tapped
        if @auto
          @auto = @key = @last = nil
          return
        end
        if list && [:UP,:DOWN].include?(key)
          @auto = key if @mode == 'single' || (@mode == 'double' && @last == key && time-@at < 0.26)
        end
        @last = @key = key
        @at, @next = time, time + (@auto ? @delay : 0.32)
        return key
      end
      @key = nil unless key == @key
      return unless (@auto || @key) && time >= @next
      @next = time + (@auto ? @delay : RPGrimoireNav.interval(time-@at))
      @auto || @key
    end
  end
end
