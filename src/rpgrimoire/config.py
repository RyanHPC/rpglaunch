"""XDG configuration. Standard library only."""
import contextlib
import errno
import fcntl
import json
import os
import re
from . import shortcuts
from pathlib import Path

APP = "rpgrimoire"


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
LOG_FILE = STATE_DIR / "rpgrimoire.log"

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
    "nwjs_mv_version": "0.29.4",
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


def use_dirs(config_dir, data_dir, state_dir, cache_dir, log_name=f"{APP}.log"):
    """Point every path derived from the four folders at these ones. Only
    migrate.py needs it: when the old folders cannot be moved, they stay in use."""
    global CONFIG_DIR, DATA_DIR, STATE_DIR, CACHE_DIR, RUNNER_DIR, RTP_DIR, \
        COVER_DIR, WINEPREFIX, CONFIG_FILE, LIBRARY_FILE, LOG_FILE
    CONFIG_DIR, DATA_DIR, STATE_DIR, CACHE_DIR = config_dir, data_dir, state_dir, cache_dir
    RUNNER_DIR = DATA_DIR / "runners"
    RTP_DIR = DATA_DIR / "rtp"
    COVER_DIR = CACHE_DIR / "covers"
    WINEPREFIX = DATA_DIR / "wineprefix"
    CONFIG_FILE = CONFIG_DIR / "config.json"
    LIBRARY_FILE = DATA_DIR / "library.json"
    LOG_FILE = STATE_DIR / log_name
    DEFAULTS["wine"]["prefix"] = str(WINEPREFIX)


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
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            # exc.errno keeps the subclass (PermissionError, ...).
            raise OSError(exc.errno, f"cannot create the folder {folder}: "
                          f"{exc.strerror or exc}. Check its permissions and free space, "
                          "or point XDG_CONFIG_HOME / XDG_DATA_HOME / XDG_STATE_HOME / "
                          "XDG_CACHE_HOME to a folder you can write") from exc


PROBLEMS = []
LIMITS = {'cover_w': (110, 320), 'cover_h': (140, 420), 'scan_max_depth': (0, 64),
          'min_bytes': (0, 2147483647), 'volume': (0, 100),
          'timeout': (5, 86400)}
OPTIONS = {'theme': ['dark', 'light', 'system', 'contrast'], 'language': ['en', 'pt-BR'],
           'view': ['grid', 'list'], 'order': ['name', 'recent', 'plays', 'engine', 'added'],
           'accent': ['amber', 'mint'], 'density': ['normal', 'compact'],
           'remove': ['ignore', 'once'], 'backend': ['auto', 'system', 'flatpak'],
           'player': ['auto', 'mpv', 'ffplay'], 'pause_game': ['stop', 'none']}


VERSION_KEYS = ('nwjs_version', 'nwjs_mv_version')
OPTIONS['auto_scroll'] = ('double','single','off')
LIMITS['scroll_delay'] = (35, 500)
LIMITS['toast_seconds'] = (1, 10)
OPTIONS.update(toolbar_key=cheats.KEYS, menu_key=('auto',) + cheats.KEYS,
               speed_indicator=('toolbar', 'toast', 'both', 'off'), cycle_speed=cheats.KEYS, hold_turbo=cheats.KEYS,
               turbo_factor=('2x', '3x', '4x'))


_TYPE_NAME = {str: 'text', int: 'a whole number', bool: 'true or false', list: 'a list of texts',
              dict: 'a JSON object', float: 'a number'}


def _show(value):
    text = json.dumps(value, ensure_ascii=False, default=repr)
    return text if len(text) <= 60 else text[:57] + '...'


class Settings(dict):
    """Settings that remember what config.json held when they were read, so
    that save() writes only what the holder changed (see `_merged`). It is a
    plain dict in every other respect; deepcopy keeps the memory."""
    synced = None


def tracked(cfg):
    """A copy of `cfg` that save() merges with later changes to the file."""
    out = Settings(cfg)
    out.synced = _copy(cfg)
    return out


def _problem(k, d, v, where):
    """Why `v` cannot be the value of the setting `k` whose default is `d`,
    or "". Rules that involve several settings are checked by validate()."""
    if type(v) is not type(d) or (isinstance(v, list) and
                                  not all(isinstance(i, str) for i in v)):
        return f'{where}: expected {_TYPE_NAME.get(type(d), type(d).__name__)}, got {_show(v)}'
    if k in LIMITS and not LIMITS[k][0] <= v <= LIMITS[k][1]:
        return (f'{where}: {_show(v)} is outside the allowed range '
                f'{LIMITS[k][0]} to {LIMITS[k][1]}')
    if k in OPTIONS and v not in OPTIONS[k]:
        return f'{where}: {_show(v)} is not one of {", ".join(map(str, OPTIONS[k]))}'
    if k in VERSION_KEYS and not re.fullmatch(r'\d{1,3}\.\d{1,3}\.\d{1,3}', v):
        return f'{where}: {_show(v)} is not a release number such as 0.120.0'
    return ''


def _normalize_shortcuts(result, user):
    keys = result['ui'].get('shortcuts')
    if not isinstance(keys, dict):
        keys = result['ui']['shortcuts'] = _copy(shortcuts.DEFAULTS)
    for name, default in shortcuts.DEFAULTS.items():
        keys[name] = shortcuts.normalize(keys.get(name), default)
    supplied = user['ui'].get('shortcuts', {}) if 'ui' in user else {}
    if isinstance(supplied, dict):
        for name in keys.keys() - supplied.keys():
            if keys[name] and keys[name] in [keys[k] for k in supplied]:
                keys[name] = ''
    return shortcuts.conflicts({k: keys[k] for k in shortcuts.DEFAULTS})


def validate(user, base=None, _path=''):
    """Return `user` merged over the defaults, or raise ValueError whose text
    names the setting (for example `video.volume`), the value and the rule."""
    base = DEFAULTS if base is None else base
    if not isinstance(user, dict):
        raise ValueError((f'{_path.rstrip(".")}: expected a JSON object, got {_show(user)}'
                          if _path else
                          f'the file must contain a JSON object ({{ ... }}), not {_show(user)}'))
    result = _deep_merge(base, user)
    pair = None
    if base is DEFAULTS and isinstance(result.get('ui'), dict):
        pair = _normalize_shortcuts(result, user)
    for k, d in base.items():
        v = result[k]
        where = _path + k
        error = _problem(k, d, v, where)
        if error:
            raise ValueError(error)
        if isinstance(d, dict) and d:
            result[k] = validate(v, d, where + '.')
    if base is DEFAULTS:
        from .profiles import check
        try:
            cheats.validate(result['cheats'])
        except ValueError as exc:
            raise ValueError(f'cheats: hotkeys must be distinct valid keys ({exc})') from None
        check(result)
        if pair:
            raise ValueError(f'ui.shortcuts: {pair[0]!r} and {pair[1]!r} cannot share a key')
        synced = getattr(user, 'synced', None)
        if synced is not None:
            result = Settings(result)
            result.synced = synced
    return result


def _prune(user, base, path, problems):
    """Delete from `user`, in place, every value that breaks its own rule."""
    for key in list(user):
        if key not in base:
            continue
        value, default = user[key], base[key]
        error = _problem(key, default, value, path + key)
        if not error:
            if isinstance(default, dict) and default:
                _prune(value, default, path + key + '.', problems)
            continue
        if isinstance(default, list) and isinstance(value, list):
            good = [i for i in value if isinstance(i, str)]
            if good:
                # One bad entry must not forget the other library folders.
                problems.append(f'{path + key}: {len(value) - len(good)} entry(ies) '
                                'that are not text were skipped')
                user[key] = good
                continue
        problems.append(error)
        del user[key]


def _prune_hotkeys(options, inherited, where, problems):
    """Drop as few hotkeys as possible until the four of them are distinct."""
    def fine(candidate):
        try:
            cheats.validate({**inherited, **candidate})
        except ValueError:
            return False
        return True
    if fine(options):
        return
    present = [k for k in cheats.HOTKEYS if k in options]
    for drop in [[k] for k in reversed(present)] + [present]:
        if fine({k: v for k, v in options.items() if k not in drop}):
            problems.append(f'{where}: hotkeys must be distinct; reset {", ".join(drop)}')
            for key in drop:
                del options[key]
            return


def _prune_profiles(data, problems):
    from .profiles import check_field
    profiles = data.get('profiles', {})
    inherited = {**DEFAULTS['cheats'], **data.get('cheats', {})}
    for gid in list(profiles):
        where, values = f'profiles.{gid}', profiles[gid]
        if not isinstance(values, dict):
            problems.append(f'{where}: expected a JSON object, got {_show(values)}')
            del profiles[gid]
            continue
        for key in ('mkxp', 'audio', 'easyrpg', 'cheats'):
            if key not in values:
                continue
            if not isinstance(values[key], dict):
                problems.append(f'{where}.{key}: expected a JSON object, got {_show(values[key])}')
                del values[key]
            else:
                _prune(values[key], DEFAULTS[key], f'{where}.{key}.', problems)
        for key in ('runner', 'soundfont', 'args', 'env'):
            if key in values:
                try:
                    check_field(key, values[key])
                except ValueError as exc:
                    problems.append(f'{where}.{key}: {exc}')
                    del values[key]
        if 'cheats' in values:
            _prune_hotkeys(values['cheats'], inherited, f'{where}.cheats', problems)


def recover(raw):
    """Validate a file that has some bad values, so that only those fall back
    to their defaults. Returns (settings, one message per dropped value).
    Raises ValueError when the file cannot be saved that way."""
    if not isinstance(raw, dict):
        validate(raw)
    data, problems = _copy(raw), []
    _prune(data, DEFAULTS, '', problems)
    if 'cheats' in data:
        _prune_hotkeys(data['cheats'], DEFAULTS['cheats'], 'cheats', problems)
    _prune_profiles(data, problems)
    keys = data.get('ui', {}).get('shortcuts')
    while isinstance(keys, dict):
        pair = _normalize_shortcuts(_deep_merge(DEFAULTS, data), data)
        mine = [name for name in reversed(pair or ()) if name in keys]
        if not mine:
            break
        # Prefer resetting the key the user changed over one left at default.
        victim = ([n for n in mine if keys[n] != shortcuts.DEFAULTS.get(n)] or mine)[0]
        problems.append(f'ui.shortcuts.{victim}: {_show(keys[victim])} is already used '
                        f'by {[n for n in pair if n != victim][0]!r}')
        del keys[victim]
    return validate(data), problems


# Sections whose unknown keys are reported (typos). Others legitimately carry
# extra keys: mkxp (functions, linker, mouse), profiles, cheats.
_CHECKED = ('audio', 'easyrpg', 'movies', 'wine', 'casefix', 'runner_paths', 'video')
_EXTRA_TOP = ('nwjs_mv', 'nwjs_mv_version')
# Read by the launcher and documented, but without a stored default.
_OPTIONAL = ('audio.trackers',)


def unknown_keys(user, base=None, _path=''):
    """Settings in `user` that RPGrimoire does not know: almost always a typo,
    which would otherwise be ignored without a word. Returns messages."""
    import difflib
    base = DEFAULTS if base is None else base
    out = []
    if not isinstance(user, dict):
        return out
    for key, value in user.items():
        if not isinstance(key, str) or key.startswith(('_', '$', '//')):
            continue
        if key not in base:
            if (base is DEFAULTS and key in _EXTRA_TOP) or _path + key in _OPTIONAL:
                continue
            near = difflib.get_close_matches(key, list(base), n=1)
            hint = f' (did you mean {_path + near[0]!r}?)' if near else ''
            out.append(f'unknown setting {_path + key!r} is ignored{hint}')
        elif isinstance(base[key], dict) and base[key] and (base is not DEFAULTS or key in _CHECKED):
            out.extend(unknown_keys(value, base[key], _path + key + '.'))
    return out


def warn(path, exc):
    import warnings
    message = f'{path}: {exc}'
    PROBLEMS.append(message)
    warnings.warn(message)


def _reason(exc):
    if isinstance(exc, json.JSONDecodeError):
        return f'it is not valid JSON ({exc.msg} at line {exc.lineno}, column {exc.colno})'
    if isinstance(exc, PermissionError):
        return f'it cannot be read ({exc.strerror}); check its permissions'
    if isinstance(exc, OSError):
        return f'it cannot be read ({exc.strerror or exc})'
    if isinstance(exc, RecursionError):
        return 'it is nested too deeply'
    if str(exc).startswith('the file '):
        return str(exc)
    return f'a setting is invalid: {exc}'


def _read():
    # utf-8-sig accepts a BOM added by a Windows editor; surrogateescape
    # keeps paths whose bytes are not valid UTF-8 readable instead of
    # discarding the whole file.
    return json.loads(CONFIG_FILE.read_text(encoding='utf-8-sig', errors='surrogateescape'))


def load():
    try:
        ensure_dirs()
    except OSError as exc:
        # Reading must still work: run with the defaults and say why settings
        # cannot be stored, instead of failing every command with a traceback.
        warn(CONFIG_DIR, f'{exc.strerror or exc}; built-in defaults are used and changes cannot be saved')
        return tracked(_copy(DEFAULTS))
    if not CONFIG_FILE.exists():
        try:
            save(DEFAULTS, only_if_missing=True)
        except OSError as exc:
            warn(CONFIG_FILE, f'{exc}; built-in defaults are used')
        return tracked(_copy(DEFAULTS))
    bad = []
    try:
        raw = _read()
        try:
            result = validate(raw)
        except ValueError:
            result, bad = recover(raw)
    except (OSError, ValueError, RecursionError) as exc:
        kept = keep_rejected()
        warn(CONFIG_FILE, f'{_reason(exc)}. The file was NOT used: built-in defaults are '
             'in effect' + (f'; a copy was kept as {kept}' if kept else '') +
             '. Fix the problem named above (or delete the file) and run again')
        return tracked(_copy(DEFAULTS))
    if bad:
        kept = keep_rejected()
        for message in bad:
            warn(CONFIG_FILE, f'{message}. This value was NOT used: its default is in effect '
                 'and the rest of the file was applied'
                 + (f'; a copy of the file was kept as {kept}' if kept else ''))
    for message in unknown_keys(raw):
        warn(CONFIG_FILE, message)
    return tracked(result)


def keep_rejected():
    """Copy a config.json that was not accepted, once per distinct content.

    The defaults used in its place are saved as soon as any setting changes
    (for example adding a library folder), which would otherwise replace the
    user's file for good. Never raises; returns the copy's name or "".
    """
    import hashlib
    try:
        raw = CONFIG_FILE.read_bytes()
        copy = CONFIG_FILE.with_name(
            f'config.rejected-{hashlib.sha1(raw).hexdigest()[:10]}.json')
        if not copy.exists():
            atomic(copy, raw)
        return copy.name
    except OSError:
        return ''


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


@contextlib.contextmanager
def locked(path):
    """Hold the lock that goes with `path` across a read-modify-write. Without
    one (no permission, unsupported filesystem) the write stays atomic."""
    handle = None
    try:
        handle = path.with_name(path.stem + '.lock').open('a')
        fcntl.flock(handle, fcntl.LOCK_EX)
    except OSError:
        pass  # see the docstring; the write itself reports real problems
    try:
        yield
    finally:
        if handle is not None:
            handle.close()


def writable_target(path):
    """Where to write `path`. A symbolic link (dotfile managers) is followed,
    so it is not replaced by a plain file. A file that exists but cannot be
    read is never overwritten: its contents would be lost without a copy."""
    if path.exists() and not os.access(path, os.R_OK):
        raise PermissionError(errno.EACCES, f'{path} cannot be read, so it was not '
                              'overwritten; fix its permissions (chmod u+rw)')
    try:
        return path.resolve() if path.is_symlink() else path
    except RuntimeError as exc:  # Python < 3.13 reports a link loop this way
        raise OSError(errno.ELOOP, f'{path} is a symbolic link loop') from exc


_MISSING = object()


def _merge3(synced, mine, theirs):
    """Three-way merge: what this process changed since `synced` wins,
    everything else is taken from the file (`theirs`)."""
    if mine == synced:
        return theirs
    if theirs == synced or theirs == mine:
        return mine
    if isinstance(mine, dict) and isinstance(theirs, dict):
        old = synced if isinstance(synced, dict) else {}
        out = {}
        for key in list(theirs) + [k for k in mine if k not in theirs]:
            value = _merge3(old.get(key, _MISSING), mine.get(key, _MISSING),
                            theirs.get(key, _MISSING))
            if value is not _MISSING:
                out[key] = value
        return out
    if all(isinstance(v, list) and all(isinstance(i, str) for i in v)
           for v in (synced, mine, theirs)):
        # Folders added or removed on either side.
        kept = [i for i in theirs if i not in synced or i in mine]
        return kept + [i for i in mine if i not in synced and i not in kept]
    return mine


def _merged(synced, cfg):
    """`cfg` plus what other processes wrote to config.json since `synced`."""
    try:
        raw = _read()
        try:
            theirs = validate(raw)
        except ValueError:
            keep_rejected()
            theirs = recover(raw)[0]
        merged = _merge3(synced, dict(cfg), dict(theirs))
        validate(merged)  # two valid halves can still clash (shortcuts, hotkeys)
    except (ValueError, RecursionError):
        keep_rejected()
        return dict(cfg)
    return merged


def save(cfg, only_if_missing=False):
    """Write the settings atomically. On failure (no permission, disk full)
    the previous file is untouched and an OSError naming the file is raised.

    Settings obtained from load() are merged with what was saved meanwhile,
    and are updated in place with the result."""
    try:
        ensure_dirs()
        with locked(CONFIG_FILE):
            if only_if_missing and CONFIG_FILE.exists():
                return
            target = writable_target(CONFIG_FILE)
            synced = getattr(cfg, 'synced', None)
            data = cfg
            backup = CONFIG_FILE.with_suffix('.pre-noctis.json')
            if CONFIG_FILE.exists():
                if not backup.exists():
                    atomic(backup, CONFIG_FILE.read_bytes())
                if synced is not None:
                    data = _merged(synced, cfg)
            atomic(target, json.dumps(data, indent=2, ensure_ascii=False)
                   .encode("utf-8", "surrogateescape"))
            if synced is not None:
                if data != cfg:
                    fresh = _copy(data)
                    cfg.clear()
                    cfg.update(fresh)
                cfg.synced = _copy(data)
    except OSError as exc:
        if str(CONFIG_DIR) in str(exc):
            raise
        raise OSError(exc.errno, f'cannot save the settings to {CONFIG_FILE}: '
                      f'{exc.strerror or exc}. The previous file was not changed') from exc
