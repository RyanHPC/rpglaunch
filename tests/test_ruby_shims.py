import tests  # noqa: F401  puts src/ on the path
import shutil
import subprocess
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
class RubyShimTests(unittest.TestCase):
    def ruby(self, body):
        proc = subprocess.run(['ruby', '-'], cwd=Path(__file__).resolve().parents[1],
                              input='''
module Audio
  def self.bgm_play(*args); end
end
ENV['RPGRIMOIRE_ZEUS'] = '0'
preload = 'src/rpgrimoire/vxace_compat.rb'
targets = [[Array, :choice], [Array, :nitems], [Hash, :index], [Object, :type],
           [File.singleton_class, :exists?], [Dir.singleton_class, :exists?]]
''' + body, capture_output=True, text=True, timeout=20)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return proc.stderr.splitlines()

    def test_fallbacks_and_log(self):
        lines = self.ruby(r'''
targets.each { |c, m| c.send(:undef_method, m) if c.method_defined?(m) }
load preload
STDERR.puts 'loaded'
2.times do
  raise unless [].choice.nil? && [false].choice == false && [1, 2].include?([1, 2].choice)
  raise unless [nil, 0, false].nitems == 2
  raise unless {a: false, b: false}.index(false) == :a && {}.index(3).nil?
  raise unless [3].index(3) == 0 && 'ab'.index('b') == 1
  raise unless 1.type == Integer && nil.type == NilClass && Class.new { def type; :own; end }.new.type == :own
  raise unless File.exists?(preload) && Dir.exists?('.') && !Dir.exists?(preload)
  raise if File.exists?(preload + '/missing')
end
''')
        hits = [line for line in lines if 'Ruby shim:' in line]
        self.assertFalse(any('Ruby shim:' in s for s in lines[:lines.index('loaded')]))
        self.assertCountEqual(hits, ['[rpgrimoire] Ruby shim: ' + name for name in
                                    ('Array#choice', 'Array#nitems', 'Hash#index', 'Object#type',
                                     'File.exists?', 'Dir.exists?')])

    def test_existing_implementations(self):
        self.ruby(r'''
targets.each do |c, m|
  c.send(:define_method, m) { |*args| :own } unless c.method_defined?(m)
end
before = targets.map { |c, m| c.instance_method(m) }
load preload
raise unless before == targets.map { |c, m| c.instance_method(m) }
''')

    def test_private_implementations(self):
        self.ruby(r'''
targets.each do |c, m|
  c.send(:define_method, m) { |*args| :own }
  c.send(:private, m)
end
load preload
targets.each { |c, m| raise unless c.private_method_defined?(m) }
''')

    def test_legacy_constants(self):
        self.ruby(r'''
%i[NIL TRUE FALSE].each { |c| Object.send(:remove_const, c) if Object.const_defined?(c, false) }
load preload
raise 'NIL' unless Object.const_defined?(:NIL) && NIL.nil?
raise 'TRUE' unless TRUE == true && FALSE == false
module DataManager; X = NIL; end
''')
