"""Read a restricted Ruby Marshal 4.8 RGSS script pack. No Ruby runtime."""
import argparse
from pathlib import Path
import re
import zlib

M = 1024 * 1024


class Reader:
    def __init__(self, raw):
        self.raw = raw
        self.pos = self.nodes = 0
        self.objects, self.symbols = [], []

    def error(self, why):
        raise ValueError(f'Marshal offset 0x{self.pos:x}: {why}')

    def take(self, n):
        if n < 0 or self.pos + n > len(self.raw):
            self.error(f'truncated or invalid size ({n})')
        self.pos += n
        return self.raw[self.pos-n:self.pos]

    def number(self):
        n = int.from_bytes(self.take(1), 'little', signed=True)
        if n == 0:
            return 0
        if abs(n) > 4:
            return n - 5 if n > 0 else n + 5
        value = int.from_bytes(self.take(abs(n)), 'little')
        return value if n > 0 else value - (1 << (-8*n))

    def count(self, cap):
        n = self.number()
        if not 0 <= n <= cap:
            self.error(f'index/size {n}, maximum {cap}')
        return n

    def read(self, depth=0):
        self.nodes += 1
        if depth > 24 or self.nodes > 250000:
            self.error('depth or object limit')
        t = self.take(1)
        if t in (b'0', b'T', b'F'):
            return {b'0': None, b'T': True, b'F': False}[t]
        if t == b'i':
            return self.number()
        if t in (b'@', b';'):
            table = self.objects if t == b'@' else self.symbols
            return table[self.count(len(table)-1)]
        if t == b':':
            sym = ('symbol', self.take(self.count(256)))
            self.symbols.append(sym)
            return sym
        if t == b'I':
            value = self.read(depth+1)
            for _ in range(self.count(32)):
                key = self.read(depth+1)
                if not isinstance(key, tuple):
                    self.error('ivar without symbol')
                self.read(depth+1)  # E/encoding metadata, never transcode zlib data
            return value
        if t == b'[':
            arr = []
            self.objects.append(arr)
            for _ in range(self.count(20000)):
                arr.append(self.read(depth+1))
            return arr
        if t == b'"':
            value = self.take(self.count(8*M))
        elif t == b'l':
            sign = self.take(1)
            if sign not in (b'+', b'-'):
                self.error('invalid Bignum')
            value = int.from_bytes(self.take(2*self.count(8)), 'little')
            if sign == b'-':
                value = -value
        else:
            self.error(f'tag {t!r} not accepted in Scripts; position after tag')
        self.objects.append(value)
        return value


def text(raw):
    try:
        return raw.decode('utf8')
    except UnicodeDecodeError:
        return raw.decode('cp932', 'replace')


def sections(path):
    with Path(path).open('rb') as f:
        raw = f.read(32*M+1)
    if len(raw) > 32*M or not raw.startswith(b'\x04\x08'):
        raise ValueError(f'expected loose Marshal 4.8 up to 32 MiB; start={raw[:4]!r}')
    r = Reader(raw)
    r.take(2)
    rows = r.read()
    if not isinstance(rows, list) or r.pos != len(raw):
        r.error('root is not an array or trailing data found')
    budget = 64*M
    compressed = 64*M
    for i, row in enumerate(rows):
        if not (isinstance(row, list) and len(row) == 3 and type(row[0]) is int
                and isinstance(row[1], bytes) and len(row[1]) <= 1024 and isinstance(row[2], bytes)):
            raise ValueError(f'#{i}: expected [id, name, zlib]')
        name = text(row[1])
        compressed -= len(row[2])
        if compressed < 0:
            raise ValueError('aggregate compressed data limit')
        obj = zlib.decompressobj()
        try:
            code = obj.decompress(row[2], min(4*M, budget)+1)
            if not obj.eof or obj.unused_data or len(code) > min(4*M, budget):
                raise zlib.error('incomplete stream, trailing data or limit of 4 MiB/section, 64 MiB total')
        except zlib.error as exc:
            raise ValueError(f'#{i} {name!r}: zlib: {exc}') from exc
        budget -= len(code)
        yield i, name, text(code)


MARK = re.compile(r'Win32API|load_module|Fmod|module\s+Audio|APPDATA|ReadProcessMemory|WriteProcessMemory|RGSSLinker|GetCursorPos|mciSendString|LoadLibrary|Graphics.play_movie|\.dll\b', re.I)


def report(path, show=()):
    for i, name, src in sections(path):
        print(f'#{i:03} {name!r}')
        hits = 0
        for line, s in enumerate(src.split('\n'), 1):
            if str(i) in show or (hits < 16 and MARK.search(s)):
                print(f'  {i:03}:{line}: {s[:2048]!r}')
                hits += 1


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('path', type=Path)
    p.add_argument('--show', nargs='+', default=[])
    a = p.parse_args()
    try:
        report(a.path, a.show)
    except (ValueError, OSError) as exc:
        p.exit(1, f'Partial inspection: {exc}. Check Game.ini and the original copy.\n')
