"""XDG configuration. Standard library only."""
import json
import os
from . import shortcuts
from pathlib import Path

APP = "rpglaunch"


def _xdg(var, fallback):
    raw = os.environ.get(var)
    return Path(raw) if raw else Path(fallback).expanduser()


CONFIG_DIR = _xdg("XDG_CONFIG_HOME", "~/.config") / APP
DATA_DIR = _xdg("XDG_DATA_HOME", "~/.local/share") / APP
STATE_DIR = _xdg("XDG_STATE_HOME", "~/.local/state") / APP
CACHE_DIR = _xdg("XDG_CACHE_HOME", "~/.cache") / APP
RUNNER_DIR = DATA_DIR / "runners"
RTP_DIR = DATA_DIR / "rtp"
COVER_DIR = CACHE_DIR / "covers"
WINEPREFIX = DATA_DIR / "wineprefix"
CONFIG_FILE = CONFIG_DIR / "config.json"
LIBRARY_FILE = DATA_DIR / "library.json"
LOG_FILE = STATE_DIR / "rpglaunch.log"

# URLs taken from the Kawariki versions.json. NOT verified.
MKXPZ_URLS = [
    "https://github.com/Orochimarufan/Kawariki/releases/download/"
    "mkxp-2.3.0-kk/mkxp-z-2.4.0-linux-x86_64.tar.xz",
    "https://github.com/Orochimarufan/Kawariki/releases/download/"
    "mkxp-2.3.0-kk/mkxp-z_2.3.1_x64.tar.xz",
]

from . import cheats

DEFAULTS = {
    "cheats": cheats.DEFAULTS,
    "profiles": {},
    "preferred": {k: "" for k in ("rm2k", "rm2k3", "rmxp", "rmvx", "rmvxace", "rmmv", "rmmz")},
    "soundfont": "",
    "audio": {"auto_soundfont": True, "convert": True, "force": []},
    "easyrpg": {"encoding": "", "backend": "auto", "warn_formats": True,
                "fix_asset_names": True},
    "library_paths": [str(Path.home() / "Games" / "RPG")],
    "scan_max_depth": 4,
    "runner_paths": {"easyrpg": "", "mkxpz": "", "nwjs": "", "nwjs_mv": "", "wine": "",
                     "ffmpeg": "", "ffprobe": ""},
    "mkxpz_urls": MKXPZ_URLS,
    "nwjs_version": "0.120.0",
    "movies": {"normalize": True, "keep_originals": True, "min_bytes": 16384},
    "video": {"bridge": True, "player": "auto", "player_path": "",
              "pause_game": "stop", "fullscreen": True, "volume": 100,
              "allow_skip": True, "refocus": True, "timeout": 7200,
              "use_managed": True,
              "managed": {"url": "", "sha256": "", "accepted": False}},
    "casefix": {"nwjs": True, "rgss": False},
    "wine": {"enabled": True, "prefix": str(WINEPREFIX), "locale": "",
             "esync": True},
    "mkxp": {"smooth_scaling": False, "fixed_aspect_ratio": True,
             "win32_compat": True, "legacy_rgss": True,
             "zeus": True, "appdata": False, "font_sub": [], "fmod_fallback": True,
             "win_resizable": True, "fullscreen": False,
             "force_egl": True},
    "ui": {"shortcuts": shortcuts.DEFAULTS, "cover_w": 180, "cover_h": 240, "theme": "dark",
           "language": "en", "view": "grid", "order": "name",
           "accent": "amber", "density": "normal", "maximized": False,
           "reduce_motion": False, "remove": "ignore"},
}


def _copy(obj):
    return json.loads(json.dumps(obj))


def _deep_merge(base, over):
    out = _copy(base)
    for key, val in over.items():
        if isinstance(val, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], val)
        else:
            out[key] = val
    return out


def ensure_dirs():
    for folder in (CONFIG_DIR, DATA_DIR, STATE_DIR, CACHE_DIR,
                   RUNNER_DIR, RTP_DIR, COVER_DIR):
        folder.mkdir(parents=True, exist_ok=True)


PROBLEMS = []
LIMITS = {'cover_w': (110, 320), 'cover_h': (140, 420), 'scan_max_depth': (0, 64),
          'min_bytes': (0, 2147483647), 'volume': (0, 100),
          'timeout': (5, 86400)}
OPTIONS = {'theme': ['dark', 'light', 'system', 'contrast'], 'language': ['en', 'pt-BR'],
           'view': ['grid', 'list'], 'order': ['name', 'recent', 'plays', 'engine', 'added'],
           'accent': ['amber', 'mint'], 'density': ['normal', 'compact'],
           'remove': ['ignore', 'once'], 'backend': ['auto', 'system', 'flatpak'],
           'player': ['auto', 'mpv', 'ffplay'], 'pause_game': ['stop', 'none']}


OPTIONS['auto_scroll'] = ('double','single','off')
LIMITS['scroll_delay'] = (35, 500)
LIMITS['toast_seconds'] = (1, 10)
OPTIONS.update(toolbar_key=cheats.KEYS, menu_key=('auto',) + cheats.KEYS,
               speed_indicator=('toolbar', 'toast', 'both', 'off'), cycle_speed=cheats.KEYS, hold_turbo=cheats.KEYS,
               turbo_factor=('2x', '3x', '4x'))


def validate(user, base=None):
    base = DEFAULTS if base is None else base
    if not isinstance(user, dict):
        raise ValueError('expected JSON object')
    result = _deep_merge(base, user)
    if base is DEFAULTS and isinstance(result.get('ui'),dict):
        keys = result['ui'].get('shortcuts')
        if not isinstance(keys,dict):
            keys = result['ui']['shortcuts'] = _copy(shortcuts.DEFAULTS)
        for name, default in shortcuts.DEFAULTS.items():
            keys[name]=shortcuts.normalize(keys.get(name), default)
        supplied = user['ui'].get('shortcuts',{}) if 'ui' in user else {}
        if isinstance(supplied,dict):
            for name in keys.keys()-supplied.keys():
                if keys[name] and keys[name] in [keys[k] for k in supplied]:
                    keys[name]=''
    for k, d in base.items():
        v = result[k]
        if type(v) is not type(d) or (isinstance(v, list) and
                                     not all(isinstance(i, str) for i in v)):
            raise ValueError(k)
        if k in LIMITS and not LIMITS[k][0] <= v <= LIMITS[k][1]:
            raise ValueError(k)
        if k in OPTIONS and v not in OPTIONS[k]:
            raise ValueError(k)
        if isinstance(d, dict) and d:
            result[k] = validate(v, d)
    if base is DEFAULTS:
        from .profiles import check
        cheats.validate(result['cheats'])
        check(result)
        pair = shortcuts.conflicts({k:result['ui']['shortcuts'][k] for k in shortcuts.DEFAULTS})
        if pair:
            raise ValueError(pair)
    return result


def warn(path, exc):
    import warnings
    message = f'{path}: {exc}'
    PROBLEMS.append(message)
    warnings.warn(message)


def load():
    ensure_dirs()
    if not CONFIG_FILE.exists():
        save(DEFAULTS)
        return _copy(DEFAULTS)
    try:
        # utf-8-sig accepts a BOM added by a Windows editor; surrogateescape
        # keeps paths whose bytes are not valid UTF-8 readable instead of
        # discarding the whole file.
        return validate(json.loads(CONFIG_FILE.read_text(
            encoding='utf-8-sig', errors='surrogateescape')))
    except (OSError, ValueError, RecursionError) as exc:
        warn(CONFIG_FILE, exc)
        keep_rejected()
        return _copy(DEFAULTS)


def keep_rejected():
    """Copy a config.json that was not accepted, once per distinct content.

    The defaults used in its place are saved as soon as any setting changes
    (for example adding a library folder), which would otherwise replace the
    user's file for good. Never raises.
    """
    import hashlib
    try:
        raw = CONFIG_FILE.read_bytes()
        copy = CONFIG_FILE.with_name(
            f'config.rejected-{hashlib.sha1(raw).hexdigest()[:10]}.json')
        if not copy.exists():
            atomic(copy, raw)
    except OSError:
        pass


def atomic(path, data):
    import tempfile
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def save(cfg):
    ensure_dirs()
    backup = CONFIG_FILE.with_suffix('.pre-noctis.json')
    if CONFIG_FILE.exists() and not backup.exists():
        original = CONFIG_FILE.read_bytes()
        atomic(backup,original)
    atomic(CONFIG_FILE, json.dumps(cfg, indent=2, ensure_ascii=False)
          .encode("utf-8", "surrogateescape"))
