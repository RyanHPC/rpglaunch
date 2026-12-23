"""Library scanning and persistent index."""
import fcntl
import hashlib
import json
import os
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path

from . import config, detect, catalog

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".rpgl", "save",
             "saves", "wineprefix"}


@dataclass
class Game:
    gid: str
    path: str
    name: str
    engine: str
    confidence: str = "none"
    evidence: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    entry: str = ""
    cover: str = ""
    runner: str = ""
    runner_override: str = ""
    has_movies: bool = False
    movie_count: int = 0
    last_played: float = 0.0
    play_count: int = 0
    last_exit_code: object = None

    alias: str = ''
    favorite: bool = False
    added: float = field(default_factory=time.time)
    memo: str = ''

    @property
    def title(self):
        return self.alias or self.name

    @property
    def label(self):
        return detect.ENGINE_LABEL.get(self.engine, "Unknown")

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        known = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in data.items() if k in known})


def make_gid(path):
    # Game folders are often shipped with Shift-JIS bytes, which Python
    # surfaces as lone surrogates. Hash the raw bytes with surrogateescape so
    # those names scan instead of raising UnicodeEncodeError. For every path
    # that is valid UTF-8 the result is identical, so existing ids hold.
    real = str(Path(path).resolve())
    return hashlib.sha1(real.encode("utf-8", "surrogateescape")).hexdigest()[:12]


def pretty_name(path):
    raw = Path(path).name.replace("_", " ").replace(".", " ")
    return " ".join(raw.split()) or Path(path).name


def scan_root(root, max_depth, min_bytes, visit=None):
    found = []
    root = Path(root).expanduser().resolve()
    if not root.is_dir():
        return found

    def walk(folder, depth):
        if depth > max_depth or (visit and not visit(folder)):
            return
        det = detect.detect(folder)
        if det.ok:
            mv = detect.has_real_movies(folder, min_bytes)
            found.append(Game(gid=make_gid(folder), path=str(folder),
                              name=pretty_name(folder), engine=det.engine,
                              confidence=det.confidence,
                              evidence=det.evidence, notes=det.notes,
                              entry=det.entry, has_movies=bool(mv),
                              movie_count=len(mv)))
            return
        try:
            with os.scandir(folder) as it:
                subs = sorted((e for e in it
                               if e.is_dir(follow_symlinks=False)
                               and e.name not in SKIP_DIRS
                               and not e.name.startswith(".")),
                              key=lambda e: e.name.lower())
        except OSError:
            return
        for sub in subs:
            walk(Path(sub.path), depth + 1)

    walk(root, 0)
    return found


def scan(cfg, visit=None):
    out, seen = [], set()
    for raw in cfg["library_paths"]:
        for g in scan_root(Path(raw), cfg["scan_max_depth"],
                           cfg["movies"]["min_bytes"], visit):
            if g.gid not in seen:
                seen.add(g.gid)
                out.append(g)
    return out


def read_rows(path):
    if not path.exists():
        return []
    games = {}
    try:
        rows = json.loads(path.read_text(
            encoding='utf-8', errors='surrogateescape'))['games']
        if not isinstance(rows, list):
            raise ValueError('games')
        for row in rows:
            try:
                g = Game.from_dict(row)
                for k, spec in Game.__dataclass_fields__.items():
                    value = getattr(g, k)
                    if spec.type is float:
                        if not isinstance(value, (int, float)) or not 0 <= value < 253402300800:
                            raise ValueError(k)
                    elif not isinstance(value, spec.type):
                        raise ValueError(k)
                if not g.gid or '/' in g.gid or not g.path or chr(0) in g.path:
                    raise ValueError('invalid identity')
                games[g.gid] = g
            except (ValueError, TypeError, AttributeError) as exc:
                config.warn(path, exc)
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        config.warn(path, exc)
    return list(games.values())


def ignored():
    return read_rows(config.LIBRARY_FILE.with_name('ignored.json'))


def save_ignored(rows):
    config.ensure_dirs()
    config.atomic(config.LIBRARY_FILE.with_name('ignored.json'),
                  json.dumps({'games': [g.to_dict() for g in rows]}, indent=2).encode())


def load_index():
    return catalog.exclude(read_rows(config.LIBRARY_FILE), ignored())


def save_index(games):
    config.ensure_dirs()
    payload = {'version': 1, 'updated': time.time(),
               'games': [g.to_dict() for g in catalog.exclude(games, ignored())]}
    config.atomic(config.LIBRARY_FILE, json.dumps(
        payload, indent=2, ensure_ascii=False).encode("utf-8", "surrogateescape"))


RUN_FIELDS = ('last_played', 'play_count', 'runner', 'last_exit_code')


def record_run(game):
    """Store the launch bookkeeping of `game` without touching anything else.

    The index is read again under a lock and only the fields a launch changes
    are copied, so games finishing at the same time (two `rpgl run`, or one
    run next to the GUI) cannot erase each other's records, and an alias or
    favorite changed while the game was open is kept.
    """
    config.ensure_dirs()
    lock = config.LIBRARY_FILE.with_name('library.lock')
    try:
        handle = lock.open('a')
    except OSError:
        handle = None
    try:
        if handle is not None:
            fcntl.flock(handle, fcntl.LOCK_EX)
        rows = load_index()
        for row in rows:
            if row.gid == game.gid:
                for name in RUN_FIELDS:
                    setattr(row, name, getattr(game, name))
                break
        else:
            rows.append(game)
        save_index(rows)
    finally:
        if handle is not None:
            handle.close()


def merge(old, new):
    blocked = ignored()
    old, new = catalog.exclude(old, blocked), catalog.exclude(new, blocked)
    by_id = {g.gid: g for g in old}
    for g in new:
        prev = by_id.get(g.gid)
        if prev:
            g.alias, g.favorite, g.added, g.memo = prev.alias, prev.favorite, prev.added, prev.memo
            g.runner_override = prev.runner_override
            g.last_played = prev.last_played
            g.play_count = prev.play_count
            g.cover = prev.cover or g.cover
            g.last_exit_code = prev.last_exit_code
    # A scan can be partial (e.g. a removable volume is offline).
    seen = {g.gid for g in new}
    return list(new) + [g for gid, g in by_id.items() if gid not in seen]


def find(games, needle):
    low = needle.lower()
    for g in games:
        if g.gid == needle or g.gid.startswith(low):
            return g
    for g in games:
        if g.name.lower() == low:
            return g
    m = [g for g in games if low in g.name.lower()]
    return m[0] if len(m) == 1 else None
