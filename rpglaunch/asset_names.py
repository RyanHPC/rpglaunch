"""Inspect loose asset basenames. Never rename or open game data."""
import os
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOTS = set('picture pictures charset chipset faceset system system2 title panorama '
            'battle battle2 battlecharset battleweapon backdrop monster gameover '
            'frame letter sound music audio movie movies graphics img'.split())
JP = re.compile(r'[ぁ-ゖァ-ヺ一-鿿]')
VALID = re.compile(r'[ぁ-ゖァ-ヺ一-鿿ー々０-９A-Za-z0-9 _().+\-]+')


def candidates(raw):
    """Return distinct plausible stems and reversible routes to each."""
    if raw.isascii():
        return {}
    try:
        text = raw.decode('utf8')
    except UnicodeDecodeError:
        routes = [('raw', raw)]
    else:
        if JP.search(text):
            return {}
        routes = []
        for codec in ('cp437', 'cp850', 'cp1252', 'latin1'):
            try:
                encoded = text.encode(codec)
                if encoded.decode(codec) == text:
                    routes.append((codec, encoded))
            except UnicodeError:
                continue
    found = {}
    for via, data in routes:
        for codec in ('cp932', 'euc_jp', 'utf8'):
            try:
                name = data.decode(codec)
                if (name.encode(codec) == data and VALID.fullmatch(name)
                        and len(JP.findall(name)) >= 2):
                    found.setdefault(name, []).append(f'{via}:{codec}')
            except UnicodeError:
                continue
    return found


def key(name):
    return unicodedata.normalize('NFC', Path(name).stem.casefold())


def inspect(root, log):
    root = Path(root).resolve()
    aliases = {}

    def visit(folder, level=0):
        if level > 32:
            log('assets: limite de profundidade; inspeção parcial')
            return
        proposals = []
        occupied = set()
        with os.scandir(os.fsencode(folder)) as entries:
            for item in entries:
                path = folder / os.fsdecode(item.name)
                occupied.add(key(path.name))
                if item.is_dir(follow_symlinks=False):
                    if level or path.name.lower() in ROOTS:
                        visit(path, level + 1)
                    elif path.name.lower() == 'www' and folder == root:
                        visit(path)
                elif level and item.is_file(follow_symlinks=False):
                    hits = candidates(os.fsencode(path.stem))
                    if not hits:
                        continue
                    log(f'assets: {ascii(str(path.relative_to(root)))} → {hits}')
                    # The on-disk name is Shift-JIS decoded as CP437 and then
                    # re-encoded as UTF-8. Reversing via CP437 recovers the
                    # original bytes; cp1252/latin1 re-encode the same glyphs
                    # to different bytes that only coincidentally decode as
                    # rare CJK. Prefer the CP437 route when it is the only one.
                    good = {n: r for n, r in hits.items() if 'cp437:cp932' in r}
                    if len(good) == 1 and all(n in good or all(
                            via.startswith(('cp1252:', 'latin1:')) for via in routes)
                            for n, routes in hits.items()):
                        hits = good
                    if len(hits) != 1:
                        log('assets: reversão ambígua; preservado')
                        continue
                    stem, routes = next(iter(hits.items()))
                    alias = stem + path.suffix
                    if ('cp437:cp932' in routes and path.suffix.isascii()
                            and len(os.fsencode(alias)) <= 255):
                        proposals.append((path, alias, key(alias)))
                    else:
                        log('assets: somente diagnóstico')
        counts = Counter(k for _, _, k in proposals)
        for path, alias, k in proposals:
            if k in occupied or counts[k] != 1:
                log(f'assets: colisão; preservado: {alias!r}')
            else:
                aliases[path] = alias

    visit(root)
    log(f'assets: {len(aliases)} alias(es) elegível(is) para EasyRPG')
    return aliases
