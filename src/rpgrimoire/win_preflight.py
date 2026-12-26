"""Offline, default-profile simulation for loose RGSS script packs."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from .script_pack import sections

DRIVER = r'''
require 'json'
module Audio
  def self.bgm_play(*); end
end
module Graphics
  def self.fullscreen=(_v); end
  def self.scale=(_v); end
end
ENV['RPGRIMOIRE_FMOD_FALLBACK'] = '1'
ENV['RPGRIMOIRE_LINKER'] = 'auto'
ENV['RPGRIMOIRE_ZEUS'] = '1'
ENV.delete('RPGRIMOIRE_RULES')
load ARGV.fetch(0)
pack = JSON.parse(STDIN.read).map { |i,n,s| [i,n,nil,s] }
original = pack.map { |r| r[3].dup }
RPGrimoireCompat.inspect_pack(pack)
partial = false
original.each_with_index do |src,i|
  next unless src.include?('Win32API')
  after = pack[i][3]
  begin
    calls = []
    stack = [RubyVM::AbstractSyntaxTree.parse(src)]
    until stack.empty?
      n = stack.pop
      receiver, method, args = n.children
      if [:CALL, :QCALL].include?(n.type) && method == :new &&
         [:CONST, :COLON2, :COLON3].include?(receiver.type) && receiver.children.last == :Win32API
        pair = args && args.type == :LIST ? args.children.take(2) : []
        values = pair.map { |a| a.children.first if a && a.type == :STR }
        calls << [n.first_lineno, n.first_column, *values]
      end
      stack.concat(n.children.grep(RubyVM::AbstractSyntaxTree::Node))
    end
    lines = after.lines
    calls.sort_by { |r| r.take(2) }.each do |line,col,dll,fn|
      base = dll.to_s.downcase.sub(/\.dll\z/, '')
      key = fn.to_s.downcase
      verdict = if after != src && !lines[line-1].to_s.byteslice(col, 32).to_s.include?('Win32API')
                  'REPLACED'
                elsif !dll || !fn
                  'DYNAMIC'
                elsif RPGrimoireCompat::SAFE.fetch(base, []).include?(key)
                  'ACCEPTED (shim)'
                elsif base == 'user32' && %w[getcursorpos screentoclient].include?(key)
                  'CONDITIONAL (mouse)'
                elsif RPGrimoireCompat::SYSTEM.include?(base)
                  'REJECTED (default)'
                else
                  'WARNING (external DLL)'
                end
      partial = true unless ['REPLACED', 'ACCEPTED (shim)'].include?(verdict)
      puts "##{i} #{pack[i][1].dump}:#{line}:#{col+1} #{dll.inspect}!#{fn.inspect} #{verdict}"
    end
  rescue SyntaxError, StandardError, SystemStackError => e
    partial = true
    puts "##{i} #{pack[i][1].dump} PARTIAL #{e.class}"
    src.each_line.with_index(1) { |s,k| puts "  #{k}: text candidate" if s.include?('Win32API') }
  end
end
exit(partial ? 2 : 0)
'''


def targets(root):
    if root.is_symlink():
        raise ValueError('symlink skipped')
    if root.is_file():
        yield root
        return
    def fail(exc):
        raise exc
    for folder, _, files in os.walk(root, onerror=fail):
        for name in sorted(files):
            if name.lower() in ('scripts.rxdata', 'scripts.rvdata', 'scripts.rvdata2',
                               'game.rgssad', 'game.rgss2a', 'game.rgss3a'):
                yield Path(folder) / name


def check(path):
    print(f'== {str(path)!r}', flush=True)
    if path.is_symlink() or not path.is_file() or path.suffix.lower() not in (
            '.rxdata', '.rvdata', '.rvdata2'):
        raise ValueError('package not opened or not a regular file')
    rows = list(sections(path))
    script = Path(__file__).with_name('vxace_compat.rb').resolve()
    result = subprocess.run(['ruby', '-EUTF-8', '-e', DRIVER, str(script)],
                            input=json.dumps(rows, ensure_ascii=False).encode(), timeout=45)
    return result.returncode == 0 and not any('\ufffd' in s for _, _, s in rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('paths', nargs='+', type=Path)
    ok = True
    for root in parser.parse_args().paths:
        try:
            found = False
            for path in targets(root):
                found = True
                try:
                    if not check(path):
                        raise ValueError('check Ruby, encoding and warnings')
                except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
                    ok = False
                    print(f'PARTIAL {str(path)!r}: {exc!r}', file=sys.stderr)
            if not found:
                raise ValueError('no standard Scripts file; specify the file directly')
        except (OSError, ValueError) as exc:
            ok = False
            print(f'PARTIAL {str(root)!r}: {exc!r}', file=sys.stderr)
    return 0 if ok else 2


if __name__ == '__main__':
    raise SystemExit(main())
