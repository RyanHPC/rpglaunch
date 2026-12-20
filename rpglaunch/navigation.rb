module RPGLaunchNav
  def self.interval(seconds)
    [0.035, 0.16 / (1 + seconds * 1.5)].max
  end

  def self.advance(offset, row, count, visible)
    target = (row - visible / 2).clamp(0, [count - visible, 0].max) * 32
    delta = target - offset
    delta.abs < 1 ? target : offset + delta * 0.32
  end

  def self.step(value, gold)
    choices = gold ? [1,10,100,1000,10000,100000,1000000] : [1,10,100]
    choices.find { |n| n > value } || 1
  end
end
