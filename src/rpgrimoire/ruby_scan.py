"""Read-only compatibility scan: python -m rpgrimoire.ruby_scan Data/Scripts.rxdata"""
import argparse
import itertools
import json
import subprocess
import sys
from pathlib import Path

from .script_pack import sections


def scan(rows, ruby='ruby', *, rgss_only=False):
    parser = Path(__file__).with_name('ruby_scan.rb')
    command = [ruby, str(parser)]
    if rgss_only:
        command.append('--rgss-only')
    rows = iter(rows)
    while batch := list(itertools.islice(rows, 12)):
        proc = subprocess.run(command, input=json.dumps(batch),
                              encoding='utf-8', capture_output=True, timeout=60)
        if proc.returncode:
            raise ValueError(f'Ripper: {proc.stderr[:1000]!r}')
        for line in proc.stdout.split('\n'):
            if line:
                yield json.loads(line)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('path', type=Path)
    p.add_argument('--ruby', default='ruby', help='local Ruby with Ripper and JSON')
    p.add_argument('--rgss-only', action='store_true', help='inventory of Win32 and RGSS extensions')
    args = p.parse_args()
    total = incomplete = 0
    counts = {}

    def source():
        nonlocal total
        for row in sections(args.path):
            total += 1
            yield row

    try:
        for i, title, line, level, item, detail in scan(source(), args.ruby, rgss_only=args.rgss_only):
            print(f'#{i:03} {title!r}:{line} [{level}] {item!r} {detail!r}')
            counts[level] = counts.get(level, 0) + 1
            incomplete += level == 'PARTIAL'
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        p.exit(2, f'Incomplete inspection: {exc}\n')
    print(f'{total} sections; findings: {counts}', file=sys.stderr)
    return 2 if incomplete else 0


if __name__ == '__main__':
    sys.exit(main())
