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


def _keep_damaged(path, reasons):
    """Copy a library file that was only partly understood, once per distinct
    content, so the next save cannot destroy what could not be read. Returns
    the copy's name, or "" when it could not be made (never raises)."""
    try:
        raw = path.read_bytes()
        copy = path.with_name(
            f'{path.stem}.damaged-{hashlib.sha1(raw).hexdigest()[:10]}{path.suffix}')
        if not copy.exists():
            config.atomic(copy, raw)
        return copy.name
    except OSError:
        return ""


def read_rows(path):
    if not path.exists():
        return []
    games = {}
    problems = []
    try:
        rows = json.loads(path.read_text(
            encoding='utf-8', errors='surrogateescape'))['games']
        if not isinstance(rows, list):
            raise ValueError("'games' must be a list")
        for row in rows:
            try:
                if not isinstance(row, dict):
                    raise ValueError('it is not a JSON object')
                missing = [k for k in ('gid', 'path', 'name', 'engine') if k not in row]
                if missing:
                    raise ValueError('missing ' + ', '.join(missing))
                g = Game.from_dict(row)
                for k, spec in Game.__dataclass_fields__.items():
                    value = getattr(g, k)
                    if spec.type is float:
                        if not isinstance(value, (int, float)) or not 0 <= value < 253402300800:
                            raise ValueError(f'invalid {k}')
                    elif not isinstance(value, spec.type):
                        raise ValueError(f'invalid {k}')
                if not g.gid or '/' in g.gid or not g.path or chr(0) in g.path:
                    raise ValueError('invalid identity')
                games[g.gid] = g
            except (ValueError, TypeError, AttributeError) as exc:
                problems.append(f'a game entry was skipped ({exc})')
    except PermissionError as exc:
        problems.append(f'cannot be read ({exc.strerror}); check its permissions')
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        problems.append(f'is not a valid game index ({type(exc).__name__}: {exc})')
    if problems:
        kept = _keep_damaged(path, problems)
        note = (f'; the original was kept as {kept}' if kept else '')
        for message in problems:
            config.warn(path, message + note)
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


def snapshot(games):
    """What `persist` compares against: every game as last read or written."""
    return {g.gid: g.to_dict() for g in games}


def _index_lock():
    """Open the shared lock file, or None when it cannot be (no folder yet,
    no permission): the atomic write still keeps the index consistent."""
    try:
        handle = config.LIBRARY_FILE.with_name('library.lock').open('a')
    except OSError:
        return None
    try:
        fcntl.flock(handle, fcntl.LOCK_EX)
    except OSError:
        handle.close()
        return None
    return handle


def persist(games, base):
    """Save a list kept in memory for a long time without erasing what other
    processes wrote meanwhile (`rpgl run` records, `rpgl set-runner`, a scan).

    `base` is the snapshot taken when `games` was last synchronised with the
    file. Under the lock the file is read again and, per game and per field,
    what this process changed (value differs from `base`) wins, anything else
    is taken from the file. Games that appeared in the file since the last
    sync are added to `games` in place; games absent from `games` but present
    in `base` were removed here and stay removed. `games` and `base` are
    updated in place and `games` is returned.
    """
    handle = _index_lock()
    try:
        disk = {g.gid: g for g in load_index()}
        mine = {g.gid for g in games}
        for g in games:
            theirs = disk.get(g.gid)
            before = base.get(g.gid)
            if theirs is None or before is None:
                continue
            now = g.to_dict()
            for name, value in theirs.to_dict().items():
                if now.get(name) == before.get(name) and value != now.get(name):
                    setattr(g, name, getattr(theirs, name))
        for gid, theirs in disk.items():
            if gid not in mine and gid not in base:
                games.append(theirs)
        save_index(games)
        base.clear()
        base.update(snapshot(games))
        return games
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
