# frozen_string_literal: true
require 'json'
require 'ripper'

class Tree < Ripper::SexpBuilderPP
  attr_reader :failure

  def on_parse_error(message)
    @failure ||= [lineno, message]
    super
  end
end

class Scan
  LITERALS = {array: Array, hash: Hash, string_literal: String,
              regexp_literal: Regexp, :@int => Integer, symbol_literal: Symbol}.freeze
  TARGETS = {
    'index' => [Hash], 'nitems' => [Array], 'choice' => [Array],
    'indices' => [Array, Hash], 'indexes' => [Array, Hash],
    'each' => [String], 'to_a' => [String, Object], 'succ' => [Time],
    'kcode' => [Regexp], 'enum_with_index' => [Array, Hash, Range],
    'enum_slice' => [Array, Hash, Range], 'enum_cons' => [Array, Hash, Range],
    'type' => [Object], 'id' => [Object], 'taint' => [Object],
    'untaint' => [Object], 'tainted?' => [Object], 'trust' => [Object],
    'untrust' => [Object], 'untrusted?' => [Object]
  }.freeze
  REVIEW = {'to_s' => [Array, Hash], 'length' => [String], 'size' => [String],
            'select' => [Hash], 'each_pair' => [Hash], 'step' => [Range],
            'fdiv' => [Integer], 'getc' => [IO]}.freeze
  CLASSES = [Array, String, Hash, Time, Object, Range, Regexp, IO].to_h { |c| [c.name, c] }

  def initialize(id, title, src)
    @id, @title, @src = id, title, src
  end

  def hit(line, level, item, text)
    puts JSON.generate([@id, @title, line, level, item, text])
  end

  def constant(n)
    return unless Array === n && [:var_ref, :const_ref, :top_const_ref].include?(n[0])
    n[1][1] if n[1][0] == :@const
  end

  def kind(n)
    return unless Array === n
    case n[0]
    when :dot2, :dot3 then Range
    when :method_add_arg then kind(n[1])
    when :call
      name = constant(n[1])
      op = n[3]
      return unless Array === op
      return Time if name == 'Time' && %w[now at utc local].include?(op[1])
      CLASSES[name] if op[1] == 'new'
    else LITERALS[n[0]]
    end
  end

  def missing(line, item, present)
    return if present
    hit(line, 'AUSENTE', item, "Ruby #{RUBY_VERSION} local, antes do preload")
  end

  def call(receiver, tok)
    return unless Array === tok
    _, m, pos = tok
    line = pos.first
    owner = constant(receiver)
    k = kind(receiver)
    if m == 'exists?'
      if %w[Dir File].include?(owner)
        missing(line, "#{owner}.exists?", (owner == 'Dir' ? Dir : File).respond_to?(:exists?))
      elsif !owner && !k
        hit(line, 'POSSÍVEL', m, 'File/Dir?')
      end
    elsif TARGETS.key?(m)
      if k
        return unless TARGETS[m].include?(k) || TARGETS[m].include?(Object)
        missing(line, "#{k}##{m}", k.public_method_defined?(m))
      elsif !owner || !CLASSES.key?(owner)
        hit(line, 'POSSÍVEL', m, "confirmar receptor: #{TARGETS[m].join('/')}")
      end
    elsif REVIEW.fetch(m, []).include?(k) || (owner == 'Marshal' && %w[load dump].include?(m)) ||
          (owner == 'Struct' && m == 'new') || (owner == 'Dir' && m == 'glob') ||
          %w[methods instance_methods singleton_methods].include?(m)
      hit(line, 'AVISO', "#{owner || k}.#{m}", 'revisar semântica')
    end
  end

  def first_line(n)
    pending = [n]
    until pending.empty?
      t = pending.pop
      next unless Array === t
      return t[2][0] if Symbol === t[0] && t[0].to_s.start_with?('@')
      pending.concat(t.reverse)
    end
    0
  end

  def visit(n)
    case n[0]
    when :call, :command_call then call(n[1], n[3])
    when :vcall, :fcall, :command
      call(nil, n[1]) if TARGETS.key?(n[1][1])
    when :aref, :aref_field
      if kind(n[1]) == String
        hit(first_line(n), 'AVISO', 'String#[]', 'índice inteiro? conferir bytes')
      end
    when :binary
      if n[2] == :=~ && (k = kind(n[1]))
        missing(first_line(n), "#{k}#=~", k.public_method_defined?(:=~))
      end
    when :@CHAR then hit(n[2][0], 'AVISO', '?c', 'caractere ou byte?')
    when :@gvar
      hit(n[2][0], 'AVISO', n[1], 'sem efeito especial em 3.0') if %w[$KCODE $SAFE].include?(n[1])
    when :var_ref, :top_const_ref, :const_ref
      name = constant(n)
      if %w[Fixnum Bignum].include?(name) && !Object.const_defined?(name, false)
        hit(n[1][2][0], 'POSSÍVEL', name, 'ausente no Ruby local; revisar Integer')
      end
    end
  end

  def run
    hit(0, 'PARCIAL', 'encoding', 'possível perda de conversão') if @src.include?("\uFFFD")
    parser = Tree.new(@src)
    root = parser.parse
    if !root || parser.error? || parser.failure
      line, reason = parser.failure || [parser.lineno, 'erro de análise']
      return hit(line, 'PARCIAL', 'sintaxe', reason)
    end
    pending = [root]
    until pending.empty?
      node = pending.pop
      next unless Array === node
      visit(node) if Symbol === node.first
      node.reverse_each { |child| pending << child if Array === child }
    end
  rescue ArgumentError, EncodingError, SystemStackError => e
    hit(0, 'PARCIAL', 'parser', e.message.scrub)
  end
end

JSON.parse(STDIN.read).each { |row| Scan.new(*row).run }
