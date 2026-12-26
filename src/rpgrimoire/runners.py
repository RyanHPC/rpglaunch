"""Builds (argv, env, cwd) for each runner. Executes nothing."""
import json
import re
import shlex
import os
import tempfile
from xml.sax.saxutils import escape
from dataclasses import dataclass
from pathlib import Path

from . import config, detect, provision, easy_backend

EASYRPG, MKXPZ, NWJS, NWJS_MV, WINE = ("easyrpg", "mkxpz", "nwjs",
                                        "nwjs_mv", "wine")
RUNNER_LABEL = {EASYRPG: "EasyRPG Player", MKXPZ: "mkxp-z",
                NWJS: "NW.js", NWJS_MV: "NW.js 0.29 (MV)", WINE: "Wine"}

# rgssVersion required by mkxp.json. Uses the engine constants
# that already exist in detect.py (confirmed in use by covers.py
# and by the tests), not a new attribute.
RGSS_VERSION = {detect.RMXP: 1, detect.RMVX: 2, detect.RMVXACE: 3}


@dataclass
class Plan:
    runner: str
    argv: list
    env: dict
    cwd: str
    reason: str

    def env_diff(self):
        return {k: v for k, v in self.env.items() if os.environ.get(k) != v}


def override_problem(override, available):
    """Why a runner requested by the user (profile, `set-runner`, `--runner`,
    `preferred`) cannot be used, or "" when it is usable or nothing was
    requested. Pure function."""
    if not override:
        return ""
    if not isinstance(override, str) or override not in RUNNER_LABEL:
        return (f"{override!r} is not a runner name (valid: "
                f"{', '.join(RUNNER_LABEL)})")
    if available.get(override):
        return ""
    return (f"runner '{override}' ({RUNNER_LABEL[override]}) was requested but is "
            "not installed or is disabled; run './rpgrimoire doctor' to see how to "
            "install it, or './rpgrimoire clear-runner <game>' to stop requesting it")


def choose(engine, has_movies, override, available):
    """Native when possible, Wine last. Pure function.

    A requested runner that cannot be used is not dropped silently: the
    returned reason starts with the explanation of the automatic fallback."""
    problem = override_problem(override, available)
    if problem:
        runner, why = choose(engine, has_movies, "", available)
        return runner, f"{problem}; using the automatic choice instead: {why}"
    if override in RUNNER_LABEL and available.get(override):
        return override, f"forced by user: {override}"

    if engine in detect.LCF_ENGINES:
        # Measured on 2026-12-09 with Burial (RM2000) on
        # XWayland+NVIDIA: RPG_RT under Wine performs a
        # DirectDraw mode switch that fails, and the game stays
        # at native size in the corner of a black screen. F4,
        # the Window argument, a Wine virtual desktop, gamescope
        # and cnc-ddraw did not fix it. EasyRPG scales correctly,
        # but does not play the .avi files. A visible game
        # without cutscenes beats an unreadable game with them.
        if available.get(EASYRPG):
            return EASYRPG, ("RM2k/2k3 without cutscenes" if not has_movies else
                             "RM2k/2k3 with cutscenes: the Player itself skips "
                             "videos (the movie bridge plays them), but Wine "
                             "does not scale the screen")
        if available.get(WINE):
            return WINE, "EasyRPG missing, Wine fallback"
        return "", "no runner for RM2k/2k3"
    if engine in detect.RGSS_ENGINES:
        if available.get(MKXPZ):
            return MKXPZ, "RGSS native through mkxp-z"
        if available.get(WINE):
            return WINE, "mkxp-z missing, Wine fallback"
        return "", "no runner for RGSS"
    if engine in detect.NWJS_ENGINES:
        if engine == detect.RMMV:
            # Measured on 2026-12-10 with Dearest Lucy (MV
            # 1.6.1): the system NW.js 0.120 aborts (SIGABRT) and
            # Wine hangs on "Now Loading". The dedicated 0.29.4
            # runtime opens the game. MZ is newer and stays on
            # the system NW.js.
            if available.get(NWJS_MV):
                return NWJS_MV, "MV on the dedicated NW.js 0.29"
            if available.get(NWJS):
                return NWJS, ("MV NW.js missing: the system runtime may "
                              "abort on older MV builds")
            if available.get(WINE):
                return WINE, "NW.js missing, Wine fallback"
            return "", "no runner for MV"
        if available.get(NWJS):
            return NWJS, "MZ native through the system NW.js"
        if available.get(WINE):
            return WINE, "NW.js missing, Wine fallback"
        return "", "no runner for MZ"
    if available.get(WINE):
        return WINE, "unknown engine, trying Wine"
    return "", "unknown engine and no Wine available"


SF_DIRS = (Path.home() / ".local/share/soundfonts", Path("/usr/share/soundfonts"),
           Path("/usr/share/sounds/sf2"))


def _usable_sf2(p):
    return p.suffix.lower() == ".sf2" and p.is_file() and os.access(p, os.R_OK)


def soundfont_problem(cfg):
    """Why the configured `soundfont` cannot be used, or "" when it is fine
    or not set. Never raises."""
    raw = cfg.get("soundfont")
    if not raw or not isinstance(raw, str):
        return ""
    try:
        p = Path(raw).expanduser().resolve()
    except (OSError, RuntimeError, ValueError):
        return f"soundfont {raw!r} is not a valid path"
    if _usable_sf2(p):
        return ""
    why = ("is not a .sf2 file" if p.suffix.lower() != ".sf2" else
           "does not exist" if not p.exists() else
           "is not a regular file" if not p.is_file() else "is not readable")
    tail = ("; looking for another bank automatically" if cfg.get("audio", {}).get("auto_soundfont")
            else "; MIDI will have no SoundFont (enable audio.auto_soundfont or fix the path)")
    return f"soundfont {str(p)!r} {why}{tail}"


def soundfont(cfg, game=None):
    raw = cfg.get("soundfont")
    if raw and isinstance(raw, str):
        p = Path(raw).expanduser().resolve()
        if _usable_sf2(p):
            return str(p)
    # A configured bank that is gone (unmounted disk, deleted file) used to
    # disable MIDI silently even with automatic lookup enabled.
    if cfg.get("audio", {}).get("auto_soundfont"):
        if game and ((Path(game) / "easyrpg.soundfont").is_file() or os.getenv("SDL_SOUNDFONTS")):
            return ""
        for folder in SF_DIRS:
            for item in sorted(folder.glob("**/*"), key=lambda f: (
                    f.name.lower() != "default.sf2", "fluidr3_gm" not in f.name.lower(),
                    "generaluser" not in f.name.lower(), str(f))):
                if item.suffix.lower() == ".sf2" and item.is_file() and os.access(item, os.R_OK):
                    return str(item)
    return ""


def compat(engine, mk):
    return mk.get("win32_compat", True) and (engine == detect.RMVXACE or
        (engine in (detect.RMXP, detect.RMVX) and mk.get("legacy_rgss", False)))


from . import cheats

def plan_easyrpg(game, cfg, exe):
    env = dict(os.environ)
    rtp = provision.rtp_dirs()
    if isinstance(exe, easy_backend.Flatpak):
        # Host /usr is not the runtime /usr. Prefer the user RTP, including links.
        for key, folder in [('rm2k', '2000'), ('rm2k3', '2003')]:
            user = config.RTP_DIR / folder
            if user.is_dir():
                rtp[key] = user
    if rtp.get("rm2k"):
        env.setdefault("RPG2K_RTP_PATH", str(rtp["rm2k"]))
    if rtp.get("rm2k3"):
        env.setdefault("RPG2K3_RTP_PATH", str(rtp["rm2k3"]))
    sf = soundfont(cfg, game)
    argv = [str(exe)] + (["--soundfont", sf] if sf else [])
    encoding = easy_backend.codepage(cfg.get("easyrpg", {}).get("encoding", ""))
    if isinstance(exe, easy_backend.Flatpak):
        try:
            argv, reason = easy_backend.sandbox(exe, game, cfg, env, sf, encoding)
        except (ValueError, OSError, RuntimeError) as exc:
            return Plan(EASYRPG, [], env, str(game), str(exc))
        return Plan(EASYRPG, argv + cheats.debug_args(cfg) if argv else argv, env, str(game), reason)
    if encoding.isdecimal():
        argv.extend(["--encoding", encoding])
    if cfg.get("_project"):
        argv.extend(["--project-path", str(cfg["_project"]), "--save-path", str(game)])
    return Plan(EASYRPG, argv + cheats.debug_args(cfg), env, str(game), "easyrpg game cwd")


def _is_utf8(value):
    """True when every string inside `value` can be written as UTF-8."""
    if isinstance(value, str):
        try:
            value.encode("utf-8")
        except UnicodeEncodeError:
            return False
        return True
    if isinstance(value, (list, tuple)):
        return all(_is_utf8(v) for v in value)
    if isinstance(value, dict):
        return all(_is_utf8(k) and _is_utf8(v) for k, v in value.items())
    return True


def _ascii_game_link(folder):
    """Path of a stable ASCII symbolic link to `folder`, for mkxp-z.

    A folder whose name is not valid UTF-8 (Shift-JIS bytes) cannot be written
    to mkxp.json, and leaving "gameFolder" out does NOT make mkxp-z use the
    launcher's working directory: unless it was built with -DWORKDIR_CURRENT,
    its main() changes into the directory of the executable first (default
    game root), and Config::read() only changes into the game when "gameFolder"
    is set (mkxp-z src/main.cpp and src/config.cpp). It would then load the
    wrong folder. chdir() follows symbolic links, so the link is enough.
    The link lives in the cache, is named after the game id and is replaced
    atomically on every launch; the game folder itself is never touched.
    """
    from .library import make_gid
    base = config.CACHE_DIR / "mkxp-games"
    base.mkdir(parents=True, exist_ok=True)
    link = base / make_gid(folder)
    tmp = base / f".{link.name}.{os.getpid()}"
    tmp.unlink(missing_ok=True)
    tmp.symlink_to(folder)
    try:
        os.replace(tmp, link)
    finally:
        tmp.unlink(missing_ok=True)
    return str(link)


def write_mkxp_json(mkxpz_exe, game, engine, cfg):
    """Confirmed by manual testing (2026-12-09): this binary, compiled
    without -DWORKDIR_CURRENT, reads mkxp.json next to itself, not in the
    game folder. Always rewrites it: the file is fully controlled by
    RPGrimoire; there is no user configuration to preserve here."""
    target = Path(mkxpz_exe).parent / "mkxp.json"
    mk = cfg.get("mkxp", {})
    selected = provision.rtp_dirs().get(engine.removeprefix("rm"))
    rtp = [str(selected)] if selected else []
    folder = str(Path(game).resolve())
    if not _is_utf8(folder):
        folder = _ascii_game_link(folder)
    data = {
        "useScriptNames": True,
        "rgssVersion": RGSS_VERSION.get(engine, 0),
        "gameFolder": folder,
        "fullscreen": bool(mk.get("fullscreen", False)),
        "winResizable": bool(mk.get("win_resizable", True)),
        "fixedAspectRatio": bool(mk.get("fixed_aspect_ratio", True)),
        "smoothScaling": bool(mk.get("smooth_scaling", False)),
        "RTP": rtp,
    }
    if compat(engine, mk):
        preload = Path(__file__).resolve().with_name("vxace_compat.rb")
        if not preload.is_file():
            raise OSError(f"Missing RPGrimoire preload: {preload}")
        data["preloadScript"] = [str(preload)]
    if mk.get("font_sub"):
        data["fontSub"] = mk["font_sub"]
    if cfg.get("_audio_root"):
        rtp.insert(0, str(cfg["_audio_root"]))
        data.setdefault("preloadScript", []).append(str(Path(__file__).with_name("audio_map.rb").resolve()))
    if cheats.contract(cfg):
        if cfg['cheats'].get('integer_scaling'):
            data.update(integerScaling=True, smoothScaling=False)
        data.update(fixedFramerate=0, syncToRefreshrate=False, vsync=False, frameSkip=False)
        script = Path(__file__).with_name('speed.rb').resolve()
        if not script.is_file():
            raise OSError(f'Missing RPGrimoire preload: {script}')
        data.setdefault('preloadScript', []).append(str(script))
    sf = soundfont(cfg)
    if sf:
        data["midiSoundFont"] = sf
    for key, value in data.items():
        if not _is_utf8(value):
            raise ValueError(f"mkxp.json: {key} is not valid UTF-8 and mkxp-z cannot read it")
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / target.name
        stage.write_text(json.dumps(data, indent=2), encoding="utf-8")
        stage.replace(target)
    return target


def plan_mkxpz(game, engine, cfg, exe, dry=False):
    if not dry:
        write_mkxp_json(exe, game, engine, cfg)
    env = dict(os.environ)
    speed = cheats.contract(cfg)
    if speed:
        env['RPGRIMOIRE_SPEED'] = speed
    mk = cfg.get("mkxp", {})
    if compat(engine, mk):
        env['RPGRIMOIRE_DIAG'] = './rpgrimoire diagnose ' + shlex.quote(str(Path(game).resolve()))
        env['RPGRIMOIRE_MOUSE'] = 'client' if mk.get('mouse') == 'client' else 'off'
        mode = mk.get('linker', 'auto')
        if isinstance(mode, list) and 2 <= len(mode) <= 3 and all(type(i) is int and 0 <= i < 20000 for i in mode):
            mode = ','.join(map(str, sorted(mode)))
        elif mode not in ('off', 'auto'):
            raise ValueError('mkxp.linker: auto, off or a list of 2/3 reviewed indices')
        env['RPGRIMOIRE_LINKER'] = mode
        rules = mk.get('functions', {})
        if not isinstance(rules, dict) or len(rules) > 128:
            raise ValueError('mkxp.functions: object with up to 128 entries')
        lines = []
        for name, value in rules.items():
            if not re.fullmatch(r'[a-zA-Z0-9_ .-]{1,90}![a-zA-Z0-9_@]{1,90}', name):
                raise ValueError('mkxp.functions: use DLL!Function')
            if value == 'stub':
                value = 0
            if value != 'fail' and not (type(value) is int and -(2**31) <= value < 2**31):
                raise ValueError('mkxp.functions: fail, stub or 32-bit integer')
            lines.append(name.lower().replace('.dll!', '!') + '=' + str(value))
        env['RPGRIMOIRE_RULES'] = '\n'.join(lines)
        env["RPGRIMOIRE_FMOD_FALLBACK"] = "1" if mk.get("fmod_fallback", True) else "0"
        env["RPGRIMOIRE_ZEUS"] = "1" if mk.get("zeus", True) else "0"
    if cfg.get("_audio_root"):
        env["RPGRIMOIRE_AUDIO_MAP"] = str(cfg["_audio_root"] / "map.tsv")
    if mk.get("appdata"):
        from .library import make_gid
        saves = config.DATA_DIR / "appdata" / make_gid(Path(game))
        if not dry:
            saves.mkdir(parents=True, exist_ok=True)
        env["APPDATA"] = str(saves)
    libdir = str(Path(exe).parent)
    prev = env.get("LD_LIBRARY_PATH", "")
    env["LD_LIBRARY_PATH"] = f"{libdir}:{prev}" if prev else libdir
    # Measured on 2026-12-09: XWayland + NVIDIA fails GLX with BadValue
    # X_GLXCreateContext; with EGL forced, mkxp-z opens through Mesa/Intel.
    if cfg.get("mkxp", {}).get("force_egl", True):
        env.setdefault("SDL_VIDEO_X11_FORCE_EGL", "1")
    return Plan(MKXPZ, [str(exe)], env, str(game),
                "mkxp-z (config written next to the binary)")


def plan_nwjs(game, cfg, exe):
    pkg = detect.package_path(game)
    pkg_dir = pkg.parent if pkg else game
    env = dict(os.environ)
    return Plan(NWJS, [str(exe), str(pkg_dir)], env, str(game), "nw <game>")

MV_FONTS_CONF = """<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig>
  <dir>/usr/share/fonts</dir>
  <dir>/usr/local/share/fonts</dir>
  <dir prefix="xdg">fonts</dir>
  <cachedir>{cache}</cachedir>
  <match target="pattern">
    <test name="family"><string>monospace</string></test>
    <edit name="family" mode="prepend" binding="strong">
      <string>DejaVu Sans Mono</string>
    </edit>
  </match>
  <match target="pattern">
    <test name="family"><string>sans-serif</string></test>
    <edit name="family" mode="prepend" binding="strong">
      <string>DejaVu Sans</string>
    </edit>
  </match>
  <match target="pattern">
    <test name="family"><string>serif</string></test>
    <edit name="family" mode="prepend" binding="strong">
      <string>DejaVu Serif</string>
    </edit>
  </match>
</fontconfig>
"""


def _mv_fontconfig():
    """Minimal fontconfig for the Chromium 65 inside NW.js 0.29:
    the modern Arch fonts.conf makes InitDefaultFont() abort
    (measured on 2026-12-10). DejaVu is present on any Arch
    installation."""
    conf_dir = config.DATA_DIR / "nwjs-mv"
    cache_dir = config.CACHE_DIR / "nwjs-mv-fonts"
    conf_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)
    conf = conf_dir / "fonts.conf"
    text = MV_FONTS_CONF.format(cache=escape(str(cache_dir)))
    try:
        current = conf.read_text(encoding="utf-8")
    except (OSError, ValueError):
        current = None
    if current != text:
        # An empty or truncated file (interrupted write, or another game
        # reading it half written) is replaced; the swap is atomic.
        config.atomic(conf, text.encode("utf-8"))
    return conf, conf_dir


def plan_nwjs_mv(game, cfg, exe, gid="", dry=False):
    """Dedicated NW.js 0.29 for MV. Three workarounds measured on
    2026-12-10 with Dearest Lucy (MV 1.6.1) on glibc 2.44 /
    XWayland+NVIDIA: libnode.so execstack, modern fontconfig and
    broken GLX."""
    pkg = detect.package_path(game)
    pkg_dir = pkg.parent if pkg else game
    env = dict(os.environ)
    tun = "glibc.rtld.execstack=2"
    cur = env.get("GLIBC_TUNABLES", "")
    env["GLIBC_TUNABLES"] = f"{cur}:{tun}" if cur else tun
    profile = config.DATA_DIR / "nwjs-mv-profiles" / (gid or game.name)
    argv = [str(exe)]
    if cfg.get("nwjs_mv", {}).get("force_egl", True):
        argv.append("--use-gl=egl")
    argv.append(f"--user-data-dir={profile}")
    argv.append(str(pkg_dir))
    conf_dir = config.DATA_DIR / "nwjs-mv"
    env["FONTCONFIG_FILE"] = str(conf_dir / "fonts.conf")
    env["FONTCONFIG_PATH"] = str(conf_dir)
    if not dry:
        _mv_fontconfig()
    return Plan(NWJS_MV, argv, env, str(game),
                "nw 0.29 MV (MV compatibility profile, dedicated fontconfig)")


def plan_wine(game, engine, cfg, wine):
    w = cfg.get("wine", {})
    env = dict(os.environ)
    prefix = w.get("prefix")
    if not isinstance(prefix, str) or not prefix.strip():
        prefix = config.WINEPREFIX  # "" would resolve to the current directory
    env["WINEPREFIX"] = str(Path(prefix).expanduser().resolve())
    env.setdefault("WINEDEBUG", "-all")
    if w.get("locale"):
        env["LANG"] = env["LC_ALL"] = w["locale"]
    if w.get("esync", True):
        env.setdefault("WINEESYNC", "1")
    pref = "RPG_RT.exe" if engine in detect.LCF_ENGINES else "Game.exe"
    exe = detect.find_exe(game, pref)
    if exe is None:
        return Plan(WINE, [], env, str(game), "no .exe found")
    return Plan(WINE, [str(wine), str(exe)], env, str(game), f"wine {exe.name}")


def build(game, engine, runner, cfg, available, dry=False, gid=""):
    game = Path(game).resolve()
    if runner in (NWJS, NWJS_MV):
        issue = detect.package_issue(detect.package_path(game))
        if issue:
            return Plan(runner, [], {}, str(game), issue)
    exe = available.get(runner)
    if exe is None:
        return Plan(runner, [], {}, str(game), "runner missing")
    if runner == EASYRPG:
        return plan_easyrpg(game, cfg, exe)
    if runner == MKXPZ:
        return plan_mkxpz(game, engine, cfg, exe, dry)
    if runner == NWJS:
        return plan_nwjs(game, cfg, exe)
    if runner == NWJS_MV:
        return plan_nwjs_mv(game, cfg, exe, gid=gid, dry=dry)
    if runner == WINE:
        return plan_wine(game, engine, cfg, exe)
    return Plan(runner, [], {}, str(game), "unknown runner")
