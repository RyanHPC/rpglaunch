"""Constroi (argv, env, cwd) para cada runner. Nao executa nada."""
import json
import os
from dataclasses import dataclass
from pathlib import Path

from . import config, detect, provision

EASYRPG, MKXPZ, NWJS, NWJS_MV, WINE = ("easyrpg", "mkxpz", "nwjs",
                                        "nwjs_mv", "wine")
RUNNER_LABEL = {EASYRPG: "EasyRPG Player", MKXPZ: "mkxp-z",
                NWJS: "NW.js", NWJS_MV: "NW.js 0.29 (MV)", WINE: "Wine"}

# rgssVersion exigido pelo mkxp.json. Usa as constantes de engine que
# ja existem em detect.py (confirmadas em uso por covers.py e nos
# tests), not a new attribute.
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


def choose(engine, has_movies, override, available):
    """Nativo quando possivel, Wine por ultimo. Funcao pura."""
    if override in RUNNER_LABEL and available.get(override):
        return override, f"forced by user: {override}"

    if engine in detect.LCF_ENGINES:
        # Medido em 2026-12-09 com Burial (RM2000) em XWayland+NVIDIA:
        # o RPG_RT no Wine faz troca de modo DirectDraw que falha, e o
        # the game stays at native size in the corner of a black screen. F4,
        # the Window argument, Wine virtual desktop, gamescope, and cnc-ddraw did not
        # fix it. EasyRPG scales correctly, but does not play the .avi files.
        # A visible game without cutscenes is better than an unreadable game with them.
        if available.get(EASYRPG):
            return EASYRPG, ("RM2k/2k3 without cutscenes" if not has_movies else
                             "RM2k/2k3 with cutscenes: EasyRPG skips "
                             "videos, but Wine does not scale the screen")
        if available.get(WINE):
            return WINE, "EasyRPG missing, Wine fallback"
        return "", "no runner for RM2k/2k3"
    if engine in detect.RGSS_ENGINES:
        if available.get(MKXPZ):
            return MKXPZ, "RGSS nativo via mkxp-z"
        if available.get(WINE):
            return WINE, "mkxp-z missing, Wine fallback"
        return "", "no runner for RGSS"
    if engine in detect.NWJS_ENGINES:
        if engine == detect.RMMV:
            # Medido em 2026-12-10 com Dearest Lucy (MV 1.6.1): o NW.js
            # 0.120 do sistema aborta (SIGABRT) e o Wine trava em
            # "Now Loading". The dedicated 0.29.4 runtime opens the game. MZ and more
            # novo e segue no NW.js do sistema.
            if available.get(NWJS_MV):
                return NWJS_MV, "MV no NW.js 0.29 dedicado"
            if available.get(NWJS):
                return NWJS, ("MV NW.js missing: the system runtime may "
                              "abortar em MV antigo")
            if available.get(WINE):
                return WINE, "NW.js missing, Wine fallback"
            return "", "no runner for MV"
        if available.get(NWJS):
            return NWJS, "MZ nativo via NW.js do sistema"
        if available.get(WINE):
            return WINE, "NW.js missing, Wine fallback"
        return "", "no runner for MZ"
    if available.get(WINE):
        return WINE, "engine desconhecida, tentando Wine"
    return "", "engine desconhecida e sem Wine"


def plan_easyrpg(game, cfg, exe):
    env = dict(os.environ)
    rtp = provision.rtp_dirs()
    if rtp.get("rm2k"):
        env["RPG2K_RTP_PATH"] = str(rtp["rm2k"])
    if rtp.get("rm2k3"):
        env["RPG2K3_RTP_PATH"] = str(rtp["rm2k3"])
    return Plan(EASYRPG, [str(exe)], env, str(game), "easyrpg game cwd")


def write_mkxp_json(mkxpz_exe, game, engine, cfg):
    """Confirmado em teste manual (2026-12-09): este binario, compilado
    without -DWORKDIR_CURRENT, reads mkxp.json next to itself, not in the
    game folder. Always rewrites it: the file is fully controlled by
    RPGLaunch; there is no user configuration to preserve here."""
    target = Path(mkxpz_exe).parent / "mkxp.json"
    mk = cfg.get("mkxp", {})
    rtp = [str(p) for k, p in provision.rtp_dirs().items()
           if p and k in ("xp", "vx", "vxace")]
    data = {
        "rgssVersion": RGSS_VERSION.get(engine, 0),
        "gameFolder": str(Path(game).resolve()),
        "fullscreen": bool(mk.get("fullscreen", False)),
        "winResizable": bool(mk.get("win_resizable", True)),
        "fixedAspectRatio": bool(mk.get("fixed_aspect_ratio", True)),
        "smoothScaling": bool(mk.get("smooth_scaling", False)),
        "RTP": rtp,
    }
    target.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return target


def plan_mkxpz(game, engine, cfg, exe, dry=False):
    if not dry:
        write_mkxp_json(exe, game, engine, cfg)
    env = dict(os.environ)
    libdir = str(Path(exe).parent)
    prev = env.get("LD_LIBRARY_PATH", "")
    env["LD_LIBRARY_PATH"] = f"{libdir}:{prev}" if prev else libdir
    # Medido em 2026-12-09: XWayland + NVIDIA falha o GLX com BadValue
    # X_GLXCreateContext; with EGL forced, mkxp-z opens through Mesa/Intel.
    if cfg.get("mkxp", {}).get("force_egl", True):
        env.setdefault("SDL_VIDEO_X11_FORCE_EGL", "1")
    return Plan(MKXPZ, [str(exe)], env, str(game),
                "mkxp-z (config gravada ao lado do binario)")


def plan_nwjs(game, cfg, exe):
    pkg_dir = game
    if not (game / "package.json").exists() and \
            (game / "www" / "package.json").exists():
        pkg_dir = game / "www"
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
    """Fontconfig minimo para o Chromium 65 do NW.js 0.29: o fonts.conf
    moderno do Arch faz InitDefaultFont() abortar (medido 2026-12-10).
    DejaVu existe em qualquer instalacao Arch."""
    conf_dir = config.DATA_DIR / "nwjs-mv"
    cache_dir = config.CACHE_DIR / "nwjs-mv-fonts"
    conf_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)
    conf = conf_dir / "fonts.conf"
    if not conf.exists():
        conf.write_text(MV_FONTS_CONF.format(cache=cache_dir),
                        encoding="utf-8")
    return conf, conf_dir


def plan_nwjs_mv(game, cfg, exe, gid="", dry=False):
    """NW.js 0.29 dedicado a MV. Tres contornos medidos em 2026-12-10
    com Dearest Lucy (MV 1.6.1) em glibc 2.44 / XWayland+NVIDIA:
    execstack do libnode.so, fontconfig moderno e GLX quebrado."""
    pkg_dir = game
    if not (game / "package.json").exists() and \
            (game / "www" / "package.json").exists():
        pkg_dir = game / "www"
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
                "nw 0.29 MV (egl, execstack off, fontconfig proprio)")


def plan_wine(game, engine, cfg, wine):
    w = cfg.get("wine", {})
    env = dict(os.environ)
    env["WINEPREFIX"] = str(Path(w.get("prefix", config.WINEPREFIX)))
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
    game = Path(game)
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
    return Plan(runner, [], {}, str(game), "runner desconhecido")
