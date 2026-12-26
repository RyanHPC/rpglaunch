"""Cutscenes ("Play Movie") for RPG Maker 2000/2003 games under EasyRPG.

Upstream status (checked against EasyRPG/Player master, Dec 2026): the Player
has no movie decoder. The "Play Movie" command only prints

    Warning: Couldn't play movie: <name>. Movie playback is not implemented (yet).

and the game carries on, so the cutscene is lost. There is no release or CI
build with FFmpeg playback, so this module offers three layers:

1. Capability detection. Inspect the installed Player (version, FFmpeg
   linkage, presence of the "not implemented" stub) and report it in the log
   and in `rpgrimoire doctor`.
2. The bridge (default). Watch the Player output. When the stub message for a
   movie appears, find the file in the game's Movie folder, freeze the Player
   (SIGSTOP on the whole process tree), play the file fullscreen with mpv (or
   ffplay), then resume the Player (SIGCONT) and refocus its window. The game
   sees the cutscene at the moment of the command and waits for it, like the
   original RPG_RT does. Nothing is written to the game folder.
3. A managed, optional, native runner slot. A Player build that really
   decodes video can be installed under the runner directory (or downloaded
   from a URL the user configured, accepted explicitly and verified with
   SHA-256). It is used for games with movies only when detection shows that
   it has video support. No such public build exists today, so nothing is
   downloaded by default.

Every failure path falls back to the previous behaviour: the game keeps
running and the cutscene is skipped.
"""
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from . import config, detect, easy_backend, provision

MANAGED_NAME = "easyrpg-video"
PLAYER_NAMES = ("easyrpg-player", "easyrpg_player")
# Text compiled into Players that have no decoder. Its presence means "no video".
STUB_MARKERS = (b"Movie playback is not implemented", b"Movie playback not supported")
FFMPEG_MARKERS = (b"libavcodec.so", b"libavformat.so")
# Output::Warning("Couldn't play movie: {}. Movie playback ...", filename)
MOVIE_LINE = re.compile(rb"Couldn't play movie: (.+?)\. Movie playback ", re.S)
ANSI = re.compile(rb"\x1b\[[0-9;?]*[A-Za-z]")
FALLBACK_CODECS = ("cp932", "cp1252", "cp1251", "cp936", "cp949", "cp950")
SHA256 = re.compile(r"[0-9a-f]{64}")
MAX_SCAN_DEPTH = 4


def cache_dir():
    return config.CACHE_DIR / "video"


def managed_dir():
    return config.RUNNER_DIR / MANAGED_NAME


def _settings(cfg):
    return (cfg or {}).get("video", {}) or {}


# --------------------------------------------------------------------------
# Capability detection
# --------------------------------------------------------------------------

@dataclass
class Capability:
    kind: str = "missing"          # missing | system | flatpak | managed
    path: str = ""
    version: str = ""
    links_ffmpeg: object = None    # True / False / None (unknown)
    stub: object = None            # True when the "not implemented" text is present
    native_video: bool = False
    notes: list = field(default_factory=list)

    def summary(self):
        if self.kind == "missing":
            return "EasyRPG Player not found"
        ver = self.version or "unknown version"
        word = {True: "yes", False: "no", None: "unknown"}
        return (f"{self.kind} {ver}: native video {'YES' if self.native_video else 'no'} "
                f"(FFmpeg linked: {word[self.links_ffmpeg]}; "
                f"'not implemented' stub: {word[self.stub]})")


_PROBE_CACHE = {}


def scan_binary(path, needles, chunk=1 << 20):
    """Which of `needles` occur in the file. Streams it, never executes it."""
    found = set()
    keep = max(len(n) for n in needles) - 1
    tail = b""
    with open(path, "rb") as fh:
        while True:
            block = fh.read(chunk)
            if not block:
                break
            data = tail + block
            found.update(n for n in needles if n in data)
            tail = data[-keep:] if keep else b""
    return found


def probe_player(exe, kind="system"):
    """Inspect an EasyRPG Player without playing anything."""
    if not exe:
        return Capability(notes=["no EasyRPG Player found"])
    if isinstance(exe, easy_backend.Flatpak):
        return Capability(
            kind="flatpak", path=str(exe), version=exe.version, native_video=False,
            notes=["the Flatpak build is not inspected; the stable Flatpak has no movie support"])
    path = Path(str(exe))
    try:
        st = path.stat()
    except OSError as exc:
        return Capability(kind=kind, path=str(path), notes=[f"cannot read the Player: {exc}"])
    key = (str(path), st.st_mtime_ns, st.st_size, kind)
    if key in _PROBE_CACHE:
        return _PROBE_CACHE[key]
    cap = Capability(kind=kind, path=str(path))
    text = easy_backend.query([str(path), "--version"]) or ""
    m = re.search(r"\d+(?:\.\d+)+", text)
    cap.version = m[0] if m else ""
    try:
        hits = scan_binary(path, STUB_MARKERS + FFMPEG_MARKERS)
    except OSError as exc:
        cap.notes.append(f"binary not readable: {exc}")
        _PROBE_CACHE[key] = cap
        return cap
    cap.stub = any(h in hits for h in STUB_MARKERS)
    cap.links_ffmpeg = any(h in hits for h in FFMPEG_MARKERS)
    if cap.stub:
        cap.notes.append("the Player prints 'Movie playback is not implemented'")
    elif not cap.links_ffmpeg:
        cap.notes.append("no FFmpeg libraries found in the binary (AppImages and "
                         "static builds cannot be inspected this way)")
    # Heuristic: FFmpeg linkage alone may only decode audio, so the stub text
    # must also be gone before the build is trusted to play movies.
    cap.native_video = bool(cap.links_ffmpeg and not cap.stub)
    _PROBE_CACHE[key] = cap
    return cap


# --------------------------------------------------------------------------
# External player (mpv, then ffplay)
# --------------------------------------------------------------------------

@dataclass
class ExtPlayer:
    kind: str    # "mpv" | "ffplay"
    path: str


def _executable(p):
    return p.is_file() and os.access(p, os.X_OK)


def find_external_player(cfg):
    v = _settings(cfg)
    manual = v.get("player_path", "")
    if manual:
        p = Path(manual).expanduser().absolute()
        if _executable(p):
            return ExtPlayer("ffplay" if "ffplay" in p.name.lower() else "mpv", str(p))
        return None
    pref = v.get("player", "auto")
    for kind in ("mpv", "ffplay"):
        if pref not in ("auto", kind):
            continue
        found = shutil.which(kind)
        if not found and kind == "ffplay":
            ffm = ((cfg or {}).get("runner_paths") or {}).get("ffmpeg", "")
            if ffm:
                sib = Path(ffm).expanduser().absolute().with_name("ffplay")
                if _executable(sib):
                    found = str(sib)
        if found:
            return ExtPlayer(kind, found)
    return None


def _input_conf(allow_skip):
    """mpv key bindings written to the cache. Skip: Esc, Enter or q.

    The file is shared by every cutscene and by games running at the same
    time, and mpv reads it at startup. It is replaced atomically, never
    truncated in place: a player starting halfway through a rewrite would
    otherwise read an empty file and have no key to leave the video with.
    """
    cache_dir().mkdir(parents=True, exist_ok=True)
    conf = cache_dir() / ("input-skip.conf" if allow_skip else "input-noskip.conf")
    text = ("ESC quit\nENTER quit\nKP_ENTER quit\nq quit\nSPACE cycle pause\n"
            if allow_skip else "").encode("utf-8")
    try:
        current = conf.read_bytes()
    except OSError:
        current = None  # absent, or unreadable: write it again
    if current != text:
        config.atomic(conf, text)
    return conf


def build_command(player, movie, cfg):
    v = _settings(cfg)
    volume = int(v.get("volume", 100))
    full = bool(v.get("fullscreen", True))
    title = "RPGrimoire movie"
    if player.kind == "ffplay":
        cmd = [player.path, "-loglevel", "error", "-nostats", "-autoexit",
               "-volume", str(volume), "-window_title", title]
        if full:
            cmd.append("-fs")
        return cmd + ["-i", str(movie)]
    cmd = [player.path, "--no-config", "--no-terminal", "--really-quiet",
           "--osc=no", "--osd-level=0", "--keep-open=no", "--idle=no",
           "--pause=no", "--sub-auto=no", "--audio-display=no",
           "--load-scripts=no", "--ytdl=no", "--cursor-autohide=always",
           "--hwdec=auto-safe", f"--volume={volume}", f"--title={title}",
           "--input-default-bindings=no",
           f"--input-conf={_input_conf(v.get('allow_skip', True))}"]
    if full:
        cmd.append("--fullscreen")
    return cmd + ["--", str(movie)]


@dataclass
class PlayResult:
    played: bool
    code: object = None
    seconds: float = 0.0
    reason: str = ""


def play_file(player, movie, cfg, popen=subprocess.Popen):
    """Run the external player on one file and wait for it. Player failures
    are reported in the result, not raised."""
    timeout = int(_settings(cfg).get("timeout", 7200))
    started = time.monotonic()
    try:
        command = build_command(player, movie, cfg)
    except OSError as exc:
        return PlayResult(False, None, 0.0,
                          f"could not write the {player.kind} key file in {cache_dir()}: {exc}")
    try:
        proc = popen(command, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    except OSError as exc:
        return PlayResult(False, None, 0.0, f"could not start {player.kind}: {exc}")
    try:
        _, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        return PlayResult(False, None, time.monotonic() - started,
                          f"{player.kind} timed out after {timeout}s and was stopped")
    except BaseException:
        proc.kill()
        proc.communicate()
        raise
    secs = time.monotonic() - started
    if proc.returncode == 0:
        return PlayResult(True, 0, secs)
    tail = (err or b"").decode("utf-8", "replace").strip().splitlines()[-1:] or [""]
    return PlayResult(False, proc.returncode, secs,
                      f"{player.kind} exited with code {proc.returncode} {tail[0]}".strip())


# --------------------------------------------------------------------------
# Locating the movie file named by the game
# --------------------------------------------------------------------------

def _key(text):
    return unicodedata.normalize("NFC", text).casefold()


class MovieIndex:
    """Case-insensitive view of the game's Movie folder (read-only).

    A file name that is not valid UTF-8 (an archive unpacked without an
    encoding keeps its Shift-JIS bytes) is also indexed under the text its
    bytes mean in each code page that can be configured, because the Player
    prints that text and a trail byte of 0x5C looks like a folder separator
    when the same bytes are read as UTF-8.
    """

    def __init__(self, root):
        self.root = Path(root)
        self.full = {}
        self.stem = {}
        self.codecs = list(FALLBACK_CODECS)
        self.refresh()

    def _forms(self, name):
        yield name
        try:
            name.encode("utf-8")
            return
        except UnicodeEncodeError:
            pass
        raw = os.fsencode(name)
        for codec in self.codecs:
            try:
                yield raw.decode(codec)
            except (UnicodeDecodeError, LookupError):
                pass

    def refresh(self):
        self.full, self.stem = {}, {}
        folder = detect._Dir(self.root).dir("Movie")
        if folder is None:
            return
        try:
            entries = sorted(folder.iterdir(),
                             key=lambda p: (p.suffix.lower() != ".avi", p.name))
        except OSError:
            return
        for e in entries:
            try:
                if not e.is_file():
                    continue
            except OSError:
                continue
            for form in self._forms(e.name):
                self.full.setdefault(_key(form), e)
                self.stem.setdefault(_key(Path(form).stem), e)

    def learn(self, encoding):
        """Index raw-byte names under the configured code page as well."""
        codec = f"cp{encoding}" if str(encoding).isdecimal() else ""
        if codec and codec not in self.codecs:
            self.codecs.insert(0, codec)
            self.refresh()

    @staticmethod
    def candidates(raw, encoding=""):
        """Possible text forms of the name bytes printed by the Player."""
        out = [raw.decode("utf-8", "surrogateescape")]
        codecs = ([f"cp{encoding}"] if str(encoding).isdecimal() else []) + list(FALLBACK_CODECS)
        for codec in codecs:
            try:
                out.append(raw.decode(codec))
            except (UnicodeDecodeError, LookupError):
                pass
        return list(dict.fromkeys(out))

    def _lookup(self, raw, encoding):
        for cand in self.candidates(raw, encoding):
            # The game never names a folder; discard anything that looks like one.
            name = cand.replace("\\", "/").rsplit("/", 1)[-1].strip()
            if not name:
                continue
            hit = self.full.get(_key(name)) or self.stem.get(_key(name))
            if hit:
                return hit
        return None

    def resolve(self, raw, encoding=""):
        self.learn(encoding)
        hit = self._lookup(raw, encoding)
        if hit is None:
            self.refresh()
            hit = self._lookup(raw, encoding)
        return hit


def parse_line(raw):
    """Movie name bytes when `raw` is the Player's "Play Movie" warning."""
    m = MOVIE_LINE.search(ANSI.sub(b"", raw))
    return m.group(1).strip() if m else None


# --------------------------------------------------------------------------
# Freezing the game while the cutscene plays
# --------------------------------------------------------------------------

def process_tree(pid, proc_root="/proc"):
    """`pid` followed by all its descendants, parents first. This matters for
    wrappers such as `flatpak run`, whose own process is not the game."""
    kids = {}
    try:
        names = os.listdir(proc_root)
    except OSError:
        return [pid]
    for name in names:
        if not name.isdigit():
            continue
        try:
            with open(os.path.join(proc_root, name, "stat"), "rb") as fh:
                data = fh.read().decode("utf-8", "replace")
            ppid = int(data.rpartition(")")[2].split()[1])
        except (OSError, ValueError, IndexError):
            continue
        kids.setdefault(ppid, []).append(int(name))
    order, seen, todo = [], set(), [pid]
    while todo:
        p = todo.pop(0)
        if p in seen:
            continue
        seen.add(p)
        order.append(p)
        todo.extend(sorted(kids.get(p, [])))
    return order


# Runs in a separate process (own session) while the game is frozen. It reads
# a pipe whose write end only the launcher holds: "done" means the game was
# resumed normally; end-of-file without it means the launcher died (SIGKILL,
# crash, power of a thread-only GUI) and the game must not stay stopped.
# Each entry is "pid:starttime"; a pid is only continued when it is still the
# same stopped process, so a recycled pid is never touched.
_THAW_GUARD = r"""
import os, signal, sys
fd, entries = int(sys.argv[1]), sys.argv[2:]
seen = b""
while True:
    try:
        chunk = os.read(fd, 64)
    except InterruptedError:
        continue
    except OSError:
        break
    if not chunk:
        break
    seen += chunk
    if b"done" in seen:
        sys.exit(0)
def state(pid):
    try:
        with open("/proc/%d/stat" % pid, "rb") as fh:
            tail = fh.read().decode("utf-8", "replace").rpartition(")")[2].split()
        return tail[0], tail[19]
    except (OSError, IndexError):
        return None, None
for item in entries:
    pid, _, start = item.partition(":")
    pid = int(pid)
    st, started = state(pid)
    if st is None or (start and started != start) or st not in "Tt":
        continue
    try:
        os.kill(pid, signal.SIGCONT)
    except OSError:
        pass
"""


def _start_time(pid, proc_root="/proc"):
    """Field 22 of /proc/<pid>/stat (clock ticks since boot), or ""."""
    try:
        with open(os.path.join(proc_root, str(pid), "stat"), "rb") as fh:
            return fh.read().decode("utf-8", "replace").rpartition(")")[2].split()[19]
    except (OSError, IndexError):
        return ""


class ThawGuard:
    """Resumes `pids` if this process dies before `release()` is called."""

    def __init__(self, pids, start_time=_start_time):
        self.pipe = None
        self.proc = None
        read, write = os.pipe()
        try:
            self.proc = subprocess.Popen(
                [sys.executable or "python3", "-c", _THAW_GUARD, str(read)]
                + [f"{p}:{start_time(p)}" for p in pids],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, pass_fds=(read,),
                start_new_session=True, close_fds=True)
            self.pipe = write
        except OSError:
            os.close(write)
            raise
        finally:
            os.close(read)

    def release(self):
        """The game was resumed: let the guard exit without signalling."""
        pipe, self.pipe = self.pipe, None
        if pipe is not None:
            try:
                os.write(pipe, b"done")
            except OSError:
                pass
            os.close(pipe)
        proc, self.proc = self.proc, None
        if proc is not None:
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


class _Terminated(BaseException):
    """Raised by the temporary SIGTERM/SIGHUP handler while a movie plays."""


class Bridge:
    """Plays a cutscene when the Player reports a Play Movie command."""

    def __init__(self, game_root, cfg, player, log, gid="", kill=os.kill,
                 tree=process_tree, popen=subprocess.Popen, make_guard=ThawGuard):
        self.make_guard = make_guard
        self.guard = None
        self.cfg = cfg
        self.player = player
        self.log = log
        self.gid = gid
        self.kill = kill
        self.tree = tree
        self.popen = popen
        self.index = MovieIndex(game_root)
        self.encoding = easy_backend.codepage((cfg.get("easyrpg") or {}).get("encoding", ""))
        self.proc = None
        self.frozen = []
        self.stats = {"requested": 0, "played": 0, "missing": 0, "failed": 0}

    def attach(self, proc):
        self.proc = proc

    def on_line(self, raw):
        """Hook for every Player output line."""
        name = parse_line(raw)
        if name is not None:
            self.handle(name)

    def handle(self, raw_name):
        self.stats["requested"] += 1
        shown = raw_name.decode("utf-8", "replace")
        movie = self.index.resolve(raw_name, self.encoding)
        if movie is None:
            self.stats["missing"] += 1
            self.log(f"[{self.gid}] movie: '{shown}' not found in Movie/, cutscene skipped")
            return
        v = _settings(self.cfg)
        self.log(f"[{self.gid}] movie: Play Movie '{shown}' -> {movie.name} "
                 f"({self.player.kind}, pause_game={v.get('pause_game', 'stop')})")
        old = self._trap_signals()
        try:
            if v.get("pause_game", "stop") == "stop":
                self._freeze()
            result = play_file(self.player, movie, self.cfg, self.popen)
        except Exception as exc:  # a cutscene problem must never break the game
            result = PlayResult(False, None, 0.0, f"unexpected error: {exc}")
        finally:
            self._thaw()
            self._restore_signals(old)
        if result.played:
            self.stats["played"] += 1
            self.log(f"[{self.gid}] movie: finished in {result.seconds:.1f}s, game resumed")
        else:
            self.stats["failed"] += 1
            self.log(f"[{self.gid}] movie: not played ({result.reason}); game resumed")
        if v.get("refocus", True):
            self._refocus()

    def _alive(self):
        return self.proc is not None and self.proc.poll() is None

    def _freeze(self):
        if not self._alive():
            return
        self.frozen = self.tree(self.proc.pid)
        try:
            # Before the first SIGSTOP: a launcher killed from now on can no
            # longer leave the game frozen for good.
            self.guard = self.make_guard(self.frozen)
        except (OSError, ValueError) as exc:
            self.guard = None
            self.log(f"[{self.gid}] movie: cannot start the resume guard ({exc}); "
                     "if the launcher is killed during the cutscene, run: kill -CONT "
                     + " ".join(map(str, self.frozen)))
        for pid in self.frozen:
            self._signal(pid, signal.SIGSTOP)

    def _thaw(self):
        if not self.frozen:
            return
        extra = self.tree(self.proc.pid) if self.proc is not None else []
        for pid in dict.fromkeys(self.frozen + extra):
            self._signal(pid, signal.SIGCONT)
        self.frozen = []
        guard, self.guard = self.guard, None
        if guard is not None:
            guard.release()

    def _signal(self, pid, sig):
        try:
            self.kill(pid, sig)
        except (ProcessLookupError, PermissionError):
            pass

    def close(self):
        """Safety net: never leave the game stopped."""
        self._thaw()

    def _trap_signals(self):
        """While the game is stopped, SIGTERM/SIGHUP must still resume it."""
        if threading.current_thread() is not threading.main_thread():
            return None

        def handler(signum, _frame):
            raise _Terminated(signum)
        old = {}
        for sig in (signal.SIGTERM, signal.SIGHUP):
            try:
                old[sig] = signal.signal(sig, handler)
            except (ValueError, OSError):
                pass
        return old

    @staticmethod
    def _restore_signals(old):
        for sig, previous in (old or {}).items():
            try:
                signal.signal(sig, previous)
            except (ValueError, OSError):
                pass

    def _refocus(self):
        """Give the keyboard back to the game window (Hyprland only)."""
        if not self._alive() or not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
            return
        tool = shutil.which("hyprctl")
        if not tool:
            return
        for pid in self.tree(self.proc.pid)[:8]:
            try:
                subprocess.run([tool, "dispatch", "focuswindow", f"pid:{pid}"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               timeout=2)
            except (OSError, subprocess.SubprocessError):
                return

    def summary(self):
        s = self.stats
        return (f"movie bridge: {s['requested']} Play Movie command(s), {s['played']} played, "
                f"{s['missing']} file(s) missing, {s['failed']} failed")


# --------------------------------------------------------------------------
# Launcher integration
# --------------------------------------------------------------------------

def setup(game, cfg, easyrpg_exe, log):
    """Bridge for this launch, or None. Logs why when there is none."""
    v = _settings(cfg)
    if not v.get("bridge", True):
        log(f"[{game.gid}] movies: bridge disabled (video.bridge=false); "
            "Play Movie commands are skipped by the Player")
        return None
    cap = probe_player(easyrpg_exe)
    log(f"[{game.gid}] movies: {cap.summary()}")
    if cap.native_video:
        log(f"[{game.gid}] movies: the Player decodes video itself, bridge not needed")
        return None
    player = find_external_player(cfg)
    if player is None:
        log(f"[{game.gid}] movies: no external video player (install mpv: "
            "sudo pacman -S mpv); Play Movie commands will be skipped")
        return None
    log(f"[{game.gid}] movies: bridge active via {player.kind} ({player.path})")
    return Bridge(game.path, cfg, player, log, gid=game.gid)


def with_managed(avail, game, cfg, log):
    """Swap in the managed video-capable Player for games that have movies."""
    from . import runners
    if (game.engine not in detect.LCF_ENGINES or not game.has_movies
            or not _settings(cfg).get("use_managed", True)
            or game.runner_override not in ("", None, runners.EASYRPG)):
        return avail
    exe, note = managed_player(cfg)
    if exe is None:
        if note:
            log(f"[{game.gid}] movies: managed video Player not used: {note}")
        return avail
    log(f"[{game.gid}] movies: using managed video Player {exe} ({note})")
    return {**avail, runners.EASYRPG: exe}


# --------------------------------------------------------------------------
# Managed native Player: lookup, integrity and verified download
# --------------------------------------------------------------------------

def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _find_exe(base):
    if not base.is_dir():
        return None
    hits = []
    for dirpath, dirs, files in os.walk(base):
        if len(Path(dirpath).relative_to(base).parts) >= MAX_SCAN_DEPTH:
            dirs[:] = []
        for name in files:
            p = Path(dirpath) / name
            if name.lower() in PLAYER_NAMES and _executable(p):
                hits.append(p)
    return sorted(hits, key=lambda p: (len(p.parts), str(p)))[0] if hits else None


def _manifest():
    try:
        return json.loads((managed_dir() / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def managed_player(cfg):
    """(path, note). `path` is None when the build is absent, fails the
    integrity check or has no detected video support."""
    exe = _find_exe(managed_dir())
    if exe is None:
        return None, ""
    man = _manifest()
    if man is not None:
        try:
            ok = man.get("exe_sha256") == _sha256(exe)
        except OSError:
            ok = False
        if not ok:
            return None, "integrity check failed (SHA-256 differs from the install manifest)"
        note = "verified against the install manifest"
    else:
        note = "hand-installed, not verified"
    cap = probe_player(exe, "managed")
    if not cap.native_video:
        return None, f"no video support detected ({cap.summary()})"
    return exe, note


def fetch_managed(cfg, log=print, download=None):
    """Install the user-configured video-capable Player. Needs an https URL, a
    SHA-256 and explicit acceptance; the hash is verified before unpacking.
    Returns the executable or None."""
    download = download or provision._download
    m = _settings(cfg).get("managed", {}) or {}
    url, digest = str(m.get("url", "")), str(m.get("sha256", "")).lower()
    if not url:
        log("video: no managed Player configured (set video.managed.url and sha256 to a "
            "build you trust; no public EasyRPG build with movie support exists)")
        return None
    if not url.startswith("https://") or not SHA256.fullmatch(digest):
        log("video: video.managed needs an https:// url and a 64-digit sha256; refusing")
        return None
    if m.get("accepted") is not True:
        log(f"video: set video.managed.accepted=true to allow downloading {url}; refusing")
        return None
    config.ensure_dirs()
    folder = cache_dir() / "downloads"
    folder.mkdir(parents=True, exist_ok=True)
    archive = folder / (Path(url).name or "easyrpg-video.tar")
    if not download(url, archive):
        log("video: download failed")
        return None
    if _sha256(archive) != digest:
        archive.unlink(missing_ok=True)
        log("video: SHA-256 mismatch, archive discarded and nothing installed")
        return None
    stage = Path(tempfile.mkdtemp(prefix=".stage-", dir=config.RUNNER_DIR))
    try:
        provision.safe_extract(archive, stage)
        exe = _find_exe(stage)
        if exe is None:
            log("video: no easyrpg-player executable inside the archive")
            return None
        exe.chmod(0o755)
        cap = probe_player(exe, "managed")
        if not cap.native_video:
            log(f"video: this build has no video support ({cap.summary()}); not installed")
            return None
        rel = exe.relative_to(stage)
        target = managed_dir()
        if target.exists():
            shutil.rmtree(target)
        stage.replace(target)
        (target / "manifest.json").write_text(json.dumps({
            "url": url, "archive_sha256": digest, "exe": str(rel),
            "exe_sha256": _sha256(target / rel)}, indent=2), encoding="utf-8")
        log(f"video: installed managed Player {target / rel}")
        return target / rel
    except (OSError, ValueError, tarfile.TarError) as exc:
        log(f"video: install failed: {exc}")
        return None
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def clear_cache(runner=False):
    """Delete cached video files (and the managed Player when `runner`)."""
    removed = []
    for t in [cache_dir()] + ([managed_dir()] if runner else []):
        if t.exists():
            shutil.rmtree(t, ignore_errors=True)
            removed.append(str(t))
    return removed


# --------------------------------------------------------------------------
# Reporting (doctor, `rpgrimoire video status`, `rpgrimoire movies`)
# --------------------------------------------------------------------------

def status(cfg, easyrpg_exe):
    exe, note = managed_player(cfg)
    return {"player": probe_player(easyrpg_exe),
            "external": find_external_player(cfg),
            "bridge_enabled": bool(_settings(cfg).get("bridge", True)),
            "managed": exe, "managed_note": note}


def doctor_lines(cfg, easyrpg_exe):
    st = status(cfg, easyrpg_exe)
    cap, ext = st["player"], st["external"]
    lines = ["Cutscenes (RM2000/2003 Play Movie):", f"  player:  {cap.summary()}"]
    lines += [f"    note: {n}" for n in cap.notes]
    if cap.native_video:
        lines.append("  mode:    native decoding by the Player (bridge not needed)")
    elif not st["bridge_enabled"]:
        lines.append("  mode:    off (video.bridge=false): cutscenes are skipped")
    elif ext:
        lines.append(f"  mode:    bridge via {ext.kind} ({ext.path}); the game is frozen "
                     "during the video and resumed afterwards")
    else:
        lines.append("  mode:    off: no external video player found, cutscenes are skipped")
        lines.append("    install: sudo pacman -S mpv   (or ffmpeg, which provides ffplay)")
    if st["managed"]:
        lines.append(f"  managed: {st['managed']} ({st['managed_note']})")
    else:
        extra = f" ({st['managed_note']})" if st["managed_note"] else ""
        lines.append(f"  managed: none{extra}. Upstream EasyRPG has no public build "
                     "with movie support")
    return lines
