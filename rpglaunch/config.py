"""XDG configuration. Standard library only."""
import json
import os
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

DEFAULTS = {
    "profiles": {},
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
    "casefix": {"nwjs": True, "rgss": False},
    "wine": {"enabled": True, "prefix": str(WINEPREFIX), "locale": "",
             "esync": True},
    "mkxp": {"smooth_scaling": False, "fixed_aspect_ratio": True,
             "win32_compat": True, "legacy_rgss": True,
             "zeus": True, "appdata": False, "font_sub": [], "fmod_fallback": True,
             "win_resizable": True, "fullscreen": False,
             "force_egl": True},
    "ui": {"cover_w": 180, "cover_h": 240, "theme": "dark"},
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


def load():
    ensure_dirs()
    if not CONFIG_FILE.exists():
        save(DEFAULTS)
        return _copy(DEFAULTS)
    try:
        user = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _copy(DEFAULTS)
    if not isinstance(user, dict):
        return _copy(DEFAULTS)
    for key, default in DEFAULTS.items():
        if key in user and not isinstance(user[key], type(default)):
            user.pop(key)
    return _deep_merge(DEFAULTS, user)


def save(cfg):
    ensure_dirs()
    tmp = CONFIG_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    tmp.replace(CONFIG_FILE)
