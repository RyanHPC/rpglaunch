"""Library scanning and persistent index."""
import hashlib
import json
import os
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path

from . import config, detect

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
    real = str(Path(path).resolve())
    return hashlib.sha1(real.encode("utf-8")).hexdigest()[:12]


def pretty_name(path):
    raw = Path(path).name.replace("_", " ").replace(".", " ")
    return " ".join(raw.split()) or Path(path).name


def scan_root(root, max_depth, min_bytes):
    found = []
    root = Path(root).expanduser().resolve()
    if not root.is_dir():
        return found

    def walk(folder, depth):
        if depth > max_depth:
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


def scan(cfg):
    out, seen = [], set()
    for raw in cfg["library_paths"]:
        for g in scan_root(Path(raw), cfg["scan_max_depth"],
                           cfg["movies"]["min_bytes"]):
            if g.gid not in seen:
                seen.add(g.gid)
                out.append(g)
    return out


def load_index():
    if not config.LIBRARY_FILE.exists():
        return []
    try:
        raw = json.loads(config.LIBRARY_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    rows = raw.get("games") if isinstance(raw, dict) else None
    games = []
    if isinstance(rows, list):
        for row in rows:
            if isinstance(row, dict) and all(isinstance(row.get(k), str)
                    for k in ("gid", "name", "path", "engine")):
                games.append(Game.from_dict(row))
    return games


def save_index(games):
    config.ensure_dirs()
    payload = {"version": 1, "updated": time.time(),
               "games": [g.to_dict() for g in games]}
    tmp = config.LIBRARY_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    tmp.replace(config.LIBRARY_FILE)


def merge(old, new):
    by_id = {g.gid: g for g in old}
    for g in new:
        prev = by_id.get(g.gid)
        if prev:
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
