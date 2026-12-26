"""RPG Maker engine detection. Standard library only, no side effects."""
import json
import os
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

RM2K, RM2K3, RMXP, RMVX = "rm2k", "rm2k3", "rmxp", "rmvx"
RMVXACE, RMMV, RMMZ, UNKNOWN = "rmvxace", "rmmv", "rmmz", "unknown"

ENGINE_LABEL = {
    RM2K: "RPG Maker 2000", RM2K3: "RPG Maker 2003", RMXP: "RPG Maker XP",
    RMVX: "RPG Maker VX", RMVXACE: "RPG Maker VX Ace",
    RMMV: "RPG Maker MV", RMMZ: "RPG Maker MZ", UNKNOWN: "Unknown",
}
ALL_ENGINES = (RM2K, RM2K3, RMXP, RMVX, RMVXACE, RMMV, RMMZ)
RGSS_ENGINES = frozenset({RMXP, RMVX, RMVXACE})
NWJS_ENGINES = frozenset({RMMV, RMMZ})
LCF_ENGINES = frozenset({RM2K, RM2K3})
RGSS_VERSION = {RMXP: 1, RMVX: 2, RMVXACE: 3}
RM2K3_ONLY_DIRS = ("battlecharset", "battleweapon", "battle2", "frame")
VIDEO_EXT = frozenset({".avi", ".mpg", ".mpeg", ".mpe", ".wmv", ".asf",
                       ".mov", ".mp4", ".avd"})
OVERRIDE_FILE = ".rpgrimoireengine"
# The name used before the rename; files already in game folders keep working.
LEGACY_OVERRIDE_FILE = ".rpglengine"


@dataclass
class Detection:
    engine: str = UNKNOWN
    confidence: str = "none"
    evidence: list = field(default_factory=list)
    entry: str = ""
    notes: list = field(default_factory=list)

    @property
    def ok(self):
        return self.engine != UNKNOWN

    @property
    def label(self):
        return ENGINE_LABEL.get(self.engine, "Unknown")

    def to_dict(self):
        return {"engine": self.engine, "confidence": self.confidence,
                "evidence": list(self.evidence), "entry": self.entry,
                "notes": list(self.notes)}


class _Dir:
    """Case-insensitive index for a directory."""

    def __init__(self, root):
        self.root = Path(root)
        self.files, self.dirs = {}, {}
        try:
            with os.scandir(self.root) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            self.dirs[e.name.lower()] = e.name
                        elif e.is_file(follow_symlinks=False):
                            self.files[e.name.lower()] = e.name
                    except OSError:
                        continue
        except OSError:
            pass

    def has_file(self, n):
        return n.lower() in self.files

    def has_dir(self, n):
        return n.lower() in self.dirs

    def file(self, n):
        r = self.files.get(n.lower())
        return self.root / r if r else None

    def dir(self, n):
        r = self.dirs.get(n.lower())
        return self.root / r if r else None

    def files_with_ext(self, ext):
        ext = ext.lower()
        return [o for low, o in self.files.items() if low.endswith(ext)]


ALIAS = {
    "2000": RM2K, "2k": RM2K, "rm2k": RM2K, "rpg2000": RM2K,
    "2003": RM2K3, "2k3": RM2K3, "rm2k3": RM2K3, "rpg2003": RM2K3,
    "xp": RMXP, "rmxp": RMXP, "vx": RMVX, "rmvx": RMVX,
    "vxace": RMVXACE, "ace": RMVXACE, "rmvxace": RMVXACE,
    "vx_ace": RMVXACE, "vx-ace": RMVXACE,
    "mv": RMMV, "rmmv": RMMV, "mz": RMMZ, "rmmz": RMMZ,
}


def _read_override(root):
    """(engine or None, name of the file that was read)."""
    path = root / OVERRIDE_FILE
    if not path.is_file():
        path = root / LEGACY_OVERRIDE_FILE
    if not path.is_file():
        return None, ""
    try:
        # utf-8-sig: Windows editors add a BOM, which would hide the name.
        parts = path.read_text(encoding="utf-8-sig", errors="replace").split()
    except OSError:
        return None, ""
    return (ALIAS.get(parts[0].lower()) if parts else None), path.name


def _nwjs_flavor(root, d):
    ev = []
    bases = [root]
    for cand in ("www", "data"):
        sub = d.dir(cand)
        if sub and sub.is_dir():
            bases.append(sub)
    for base in bases:
        jsdir = _Dir(base).dir("js")
        if not jsdir:
            continue
        try:
            names = {p.name.lower() for p in jsdir.iterdir() if p.is_file()}
        except OSError:
            continue
        rel = jsdir.relative_to(root)
        if "rmmz_core.js" in names:
            return RMMZ, ev + [f"{rel}/rmmz_core.js"]
        if "rpg_core.js" in names:
            return RMMV, ev + [f"{rel}/rpg_core.js"]
        if any(n.startswith("rmmz_") for n in names):
            return RMMZ, ev + [f"{rel}/rmmz_*.js"]
        if any(n.startswith("rpg_") for n in names):
            return RMMV, ev + [f"{rel}/rpg_*.js"]
    for base in bases:
        if (base / "effects").is_dir():
            return RMMZ, ev + ["effects/ (typical of MZ)"]
    return UNKNOWN, []


def _lcf_flavor(root, d):
    hits = [n for n in RM2K3_ONLY_DIRS if d.has_dir(n)]
    if hits:
        return RM2K3, "low", ["2003-only folders: " + ", ".join(sorted(hits))]
    ini = d.file("RPG_RT.ini")
    if ini is not None:
        try:
            text = ini.read_text(encoding="latin-1", errors="replace").lower()
        except OSError:
            text = ""
        if "2003" in text:
            return RM2K3, "low", ["RPG_RT.ini mentions 2003"]
    return RM2K, "low", ["no 2003 marker; assuming 2000"]


def _exe_is_nwjs_package(path):
    try:
        if not zipfile.is_zipfile(path):
            return False
        with zipfile.ZipFile(path) as zf:
            return any(n.lower().endswith("package.json")
                       for n in zf.namelist())
    except (OSError, ValueError, NotImplementedError, zipfile.BadZipFile):
        # A damaged or unsupported archive header is simply not a package.
        return False


def package_path(root):
    d = _Dir(root)
    www = d.dir("www")
    return d.file("package.json") or (www and _Dir(www).file("package.json"))


def package_issue(pkg):
    if not pkg:
        return "NW.js needs an unpacked package.json"
    if pkg.name != "package.json":
        return "NW.js needs the exact filename package.json"
    try:
        data = json.loads(pkg.read_text(encoding="utf-8-sig"))
    except (ValueError, OSError, RecursionError):
        return f"Unreadable or invalid JSON: {pkg}"
    if not isinstance(data, dict) or not isinstance(data.get("main"), str) or not data["main"].strip():
        return f"Missing NW.js main: {pkg}"
    return ""


def detect(root):
    root = Path(root)
    if not root.is_dir():
        return Detection(notes=["path is not a directory"])
    forced, override = _read_override(root)
    if forced:
        return Detection(engine=forced, confidence="high",
                         evidence=[f"{override} forces {forced}"])
    d = _Dir(root)

    www = d.dir("www")
    pkg = d.file("package.json") or (www and _Dir(www).file("package.json"))
    if pkg:
        engine, ev = _nwjs_flavor(root, d)
        if engine != UNKNOWN:
            entry = str(pkg.relative_to(root))
            issue = package_issue(pkg)
            return Detection(engine=engine, confidence="medium" if issue else "high",
                             evidence=[entry] + ev, entry=entry,
                             notes=[issue] if issue else [])

    data_dir = d.dir("Data")
    if data_dir is not None and data_dir.is_dir():
        dd = _Dir(data_dir)
        for ext, eng in ((".rvdata2", RMVXACE), (".rvdata", RMVX),
                         (".rxdata", RMXP)):
            if dd.files_with_ext(ext):
                return Detection(engine=eng, confidence="high",
                                 evidence=[f"Data/*{ext}"], entry="Game.ini")

    for fname, eng in (("Game.rgss3a", RMVXACE), ("Game.rgss2a", RMVX),
                       ("Game.rgssad", RMXP)):
        if d.has_file(fname):
            return Detection(engine=eng, confidence="high",
                             evidence=[fname], entry=fname)
    for ext, eng in ((".rgss3a", RMVXACE), (".rgss2a", RMVX),
                     (".rgssad", RMXP)):
        found = d.files_with_ext(ext)
        if found:
            return Detection(engine=eng, confidence="medium",
                             evidence=[found[0]], entry=found[0])

    if d.has_file("Game.ini"):
        try:
            text = d.file("Game.ini").read_text(
                encoding="latin-1", errors="replace").lower()
        except OSError:
            text = ""
        for key, eng, lab in (("rgss3", RMVXACE, "RGSS3"),
                              ("rgss2", RMVX, "RGSS2"),
                              ("rgss1", RMXP, "RGSS1")):
            if key in text:
                return Detection(engine=eng, confidence="medium",
                                 evidence=[f"Game.ini: {lab}"],
                                 entry="Game.ini")

    if d.has_file("RPG_RT.ldb"):
        eng, conf, ev = _lcf_flavor(root, d)
        det = Detection(engine=eng, confidence=conf,
                        evidence=["RPG_RT.ldb"] + ev, entry="RPG_RT.ldb")
        if not d.has_file("RPG_RT.lmt"):
            det.notes.append("RPG_RT.lmt is missing; project may be incomplete")
        det.notes.append("2000 vs 2003 is a heuristic; the runner detects the version")
        return det

    for name in d.files_with_ext(".exe"):
        exe = root / name
        try:
            big = exe.stat().st_size > 4 * 1024 * 1024
        except OSError:
            big = False
        if big and _exe_is_nwjs_package(exe):
            return Detection(engine=RMMV, confidence="low",
                             evidence=[f"{name} is a zipped NW.js package"],
                             entry=name,
                             notes=["archive must be extracted before running"])

    return Detection(notes=["no RPG Maker marker found"])


def has_real_movies(root, min_bytes=16384):
    root = Path(root)
    movie_dir = _Dir(root).dir("Movie")
    if movie_dir is None or not movie_dir.is_dir():
        return []
    out = []
    try:
        for e in sorted(movie_dir.iterdir()):
            if not e.is_file() or e.suffix.lower() not in VIDEO_EXT:
                continue
            try:
                if e.stat().st_size < min_bytes:
                    continue
            except OSError:
                continue
            out.append(e)
    except OSError:
        return []
    return out


def find_exe(root, preferred="RPG_RT.exe"):
    d = _Dir(root)
    hit = d.file(preferred)
    if hit:
        return hit
    for name in sorted(d.files_with_ext(".exe")):
        if name.lower().startswith(("unins", "setup", "config", "vcredist")):
            continue
        return Path(root) / name
    return None
