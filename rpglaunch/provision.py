"""Locates runners. Downloads only on request (doctor --net)."""
import http.client
import lzma
import os
import shutil
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import zlib
from pathlib import Path

from . import config, easy_backend

SEARCH = {
    "easyrpg": ["easyrpg-player", "easyrpg_player"],
    "nwjs": ["nw", "nwjs"],
    "nwjs_mv": ["nw", "nwjs"],
    "wine": ["wine"],
    "ffmpeg": ["ffmpeg"],
    "ffprobe": ["ffprobe"],
    "mkxpz": ["mkxp-z", "mkxp-z.x86_64", "mkxp"],
}
BUNDLED = {
    "mkxpz": [config.RUNNER_DIR / "mkxp-z" / "mkxp-z",
              config.RUNNER_DIR / "mkxp-z" / "mkxp-z.x86_64",
              config.RUNNER_DIR / "mkxpz.AppImage",
              Path.home() / ".local/bin/mkxpz.AppImage"],
    "nwjs": [config.RUNNER_DIR / "nwjs" / "nw"],
    "nwjs_mv": [config.RUNNER_DIR / "nwjs-mv" / "nw"],
}
# nwjs and nwjs_mv look for binaries with the same name ("nw");
# keeping each runtime in its own subdirectory prevents the
# generic lookup from finding the MV 0.29 runtime.
SCAN_SUBDIR = {"nwjs": "nwjs", "nwjs_mv": "nwjs-mv"}
# Runners that must NEVER fall back to a system binary on PATH.
NO_SYSTEM = frozenset({"nwjs_mv"})
MAX_SCAN_DEPTH = 4
# Folders of RUNNER_DIR that hold something other than a generic runner. The
# managed video Player (video.MANAGED_NAME) has its own integrity check and
# opt-in rules; it must never be found by the generic lookup below.
MANAGED_DIRS = frozenset({"easyrpg-video"})
STALE_PART_SECONDS = 3600


def _scan_runner_dir(kind):
    """Searches for the binary inside RUNNER_DIR, including subfolders
    with versioned names (mkxp-z-2.4.0-linux-x86_64/mkxp-z)."""
    names = {n.lower() for n in SEARCH.get(kind, [])}
    sub = SCAN_SUBDIR.get(kind, "")
    base = config.RUNNER_DIR / sub if sub else config.RUNNER_DIR
    if not names or not base.is_dir():
        return None
    hits = []
    for dirpath, dirs, files in os.walk(base):
        depth = len(Path(dirpath).relative_to(base).parts)
        if depth == 0:
            # Half-installed ".stage-*" folders and the managed video slot.
            dirs[:] = [d for d in dirs
                       if not d.startswith(".") and d not in MANAGED_DIRS]
        if depth >= MAX_SCAN_DEPTH:
            dirs[:] = []
        for name in files:
            if name.lower() in names:
                p = Path(dirpath) / name
                if p.is_file() and os.access(p, os.X_OK):
                    hits.append(p)
    return sorted(hits, key=lambda p: (len(p.parts), str(p)))[0] if hits else None


def which(kind, cfg=None):
    manual = ((cfg or {}).get("runner_paths") or {}).get(kind, "")
    if manual:
        p = Path(manual).expanduser().absolute()
        if p.is_file() and os.access(p, os.X_OK):
            return p
    for hint in BUNDLED.get(kind, []):
        if hint.is_file() and os.access(hint, os.X_OK):
            return hint
    found = _scan_runner_dir(kind)
    if found:
        return found
    if kind in NO_SYSTEM:
        # The system nw 0.120 aborts on older MV builds (measured
        # with Dearest Lucy, MV 1.6.1); MV needs the dedicated
        # 0.29 runtime on the test system.
        return None
    for name in SEARCH.get(kind, []):
        f = shutil.which(name)
        if f:
            return Path(f)
    return None


def report(cfg):
    result = {k: which(k, cfg) for k in SEARCH}
    result['easyrpg'] = easy_backend.select(result['easyrpg'], cfg)
    return result


def _drop_stale_parts(dest):
    """Remove ".part" files left behind by a download that was killed."""
    for part in dest.parent.glob(dest.name + ".*.part"):
        try:
            if time.time() - part.stat().st_mtime > STALE_PART_SECONDS:
                part.unlink()
        except OSError:
            pass


def _download(url, dest):
    """Download `url` to `dest`. True only for a complete file.

    The body goes to a private temporary file that replaces `dest` atomically
    once its size matches Content-Length. http.client does not raise when the
    server closes early and the caller reads in blocks, so a short body used
    to be accepted and cached as if it were the whole archive.
    """
    req = urllib.request.Request(url, headers={"User-Agent": "rpglaunch"})
    tmp = None
    try:
        _drop_stale_parts(dest)
        with urllib.request.urlopen(req, timeout=60) as r:
            expected = r.headers.get("Content-Length")
            fd, name = tempfile.mkstemp(prefix=dest.name + ".", suffix=".part",
                                        dir=dest.parent)
            tmp = Path(name)
            with os.fdopen(fd, "wb") as fh:
                shutil.copyfileobj(r, fh)
        if expected and expected.strip().isdigit() and \
                tmp.stat().st_size != int(expected):
            return False
        os.replace(tmp, dest)
        return True
    except (urllib.error.URLError, http.client.HTTPException, OSError,
            TimeoutError):
        return False
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def safe_extract(archive, dest):
    """Unpack a tar archive, refusing paths, links and devices that escape `dest`.
    Works on Pythons without tarfile extraction filters (before 3.11.4).
    A truncated or corrupt compressed stream is reported as tarfile.ReadError,
    never as the EOFError / zlib.error / LZMAError the decompressors raise."""
    root = dest.resolve()
    try:
        with tarfile.open(archive) as tf:
            members = tf.getmembers()
            for m in members:
                target = (root / m.name).resolve()
                if not target.is_relative_to(root):
                    raise ValueError(f"unsafe path in archive: {m.name}")
                if m.isdev() or m.isfifo():
                    raise ValueError(f"special file in archive: {m.name}")
                if m.issym() and not (target.parent / m.linkname).resolve().is_relative_to(root):
                    raise ValueError(f"unsafe link in archive: {m.name}")
                if m.islnk() and not (root / m.linkname).resolve().is_relative_to(root):
                    raise ValueError(f"unsafe link in archive: {m.name}")
            kw = {"filter": "data"} if hasattr(tarfile, "data_filter") else {}
            tf.extractall(root, members=members, **kw)
    except (EOFError, zlib.error, lzma.LZMAError) as exc:
        raise tarfile.ReadError(f"truncated or corrupt archive: {exc}") from exc


def _extract(archive, target, exe_names):
    try:
        safe_extract(archive, Path(target))
    except (tarfile.TarError, OSError, ValueError):
        return None
    for name in exe_names:
        for f in target.rglob(name):
            if f.is_file():
                f.chmod(0o755)
                return f
    return None


def _install(url, target, exe_names):
    """Extract the cached archive, downloading it first when it is absent.

    An archive that cannot be extracted is truncated or corrupt: the remains
    of a download that was interrupted. It used to be reused forever, so
    `rpgl doctor --net` never recovered until the file was deleted by hand.
    Discard it and download it once more, and never keep an archive that
    could not be unpacked.
    """
    arc = config.CACHE_DIR / Path(url).name
    cached = arc.exists()
    if not cached and not _download(url, arc):
        return None
    got = _extract(arc, target, exe_names)
    if got:
        return got
    arc.unlink(missing_ok=True)
    if cached and _download(url, arc):
        got = _extract(arc, target, exe_names)
        if got:
            return got
        arc.unlink(missing_ok=True)
    return None


def fetch_mkxpz(cfg):
    config.ensure_dirs()
    target = config.RUNNER_DIR / "mkxp-z"
    target.mkdir(parents=True, exist_ok=True)
    for url in cfg.get("mkxpz_urls", config.MKXPZ_URLS):
        got = _install(url, target, ("mkxp-z", "mkxp-z.x86_64"))
        if got:
            return got
    return None


def fetch_nwjs(cfg):
    v = cfg.get("nwjs_version", "0.120.0")
    url = f"https://dl.nwjs.io/v{v}/nwjs-v{v}-linux-x64.tar.gz"
    config.ensure_dirs()
    target = config.RUNNER_DIR / "nwjs"
    target.mkdir(parents=True, exist_ok=True)
    return _install(url, target, ("nw",))


def fetch_nwjs_mv(cfg):
    """MV-era NW.js. Version 0.29.4 was measured with Dearest Lucy (MV 1.6.1)."""
    v = cfg.get("nwjs_mv_version", "0.29.4")
    url = f"https://dl.nwjs.io/v{v}/nwjs-v{v}-linux-x64.tar.gz"
    config.ensure_dirs()
    target = config.RUNNER_DIR / "nwjs-mv"
    target.mkdir(parents=True, exist_ok=True)
    return _install(url, target, ("nw",))


def rtp_dirs():
    probes = {
        "rm2k": [Path("/usr/share/easyrpg/rtp/2000"), config.RTP_DIR / "2000"],
        "rm2k3": [Path("/usr/share/easyrpg/rtp/2003"), config.RTP_DIR / "2003"],
        "xp": [config.RTP_DIR / "xp"],
        "vx": [config.RTP_DIR / "vx"],
        "vxace": [config.RTP_DIR / "vxace"],
    }
    return {k: next((p for p in ps if p.is_dir()), None)
            for k, ps in probes.items()}
