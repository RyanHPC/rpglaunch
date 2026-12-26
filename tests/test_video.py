"""Cutscene bridge, capability detection and the managed video Player.

Everything runs against fakes: shell/Python scripts stand in for the EasyRPG
Player, mpv and downloads. No real game, FFmpeg or network is used.
"""
import tests  # noqa: F401  puts src/ on the path
import contextlib
import hashlib
import io
import json
import os
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import textwrap
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from rpgrimoire import cli, config, easy_backend, launcher, library, provision, video

from tests.fixtures import rm2k3

LINE = b"Warning: Couldn't play movie: %s. Movie playback is not implemented (yet).\n"


def script(path, body, shebang="#!/bin/sh"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{shebang}\n{body}\n")
    path.chmod(0o755)
    return path


def fake_player(path, version="0.8.1.1", extra=""):
    """A stand-in for easyrpg-player: answers --version, embeds `extra` text."""
    return script(path, f'# {extra}\n[ "$1" = --version ] && echo "EasyRPG Player {version}"\nexit 0')


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.cache = self.base / "cache"
        self.runners = self.base / "runners"
        self.runners.mkdir()
        for mock in (patch.object(config, "CACHE_DIR", self.cache),
                     patch.object(config, "RUNNER_DIR", self.runners),
                     patch.object(config, "ensure_dirs", lambda: (self.cache.mkdir(exist_ok=True),
                                                                  self.runners.mkdir(exist_ok=True))),
                     patch.object(video, "_PROBE_CACHE", {})):
            mock.start()
            self.addCleanup(mock.stop)
        self.cfg = config.validate({})


class ParseLine(unittest.TestCase):
    def test_stub_message(self):
        self.assertEqual(video.parse_line(LINE % b"Intro"), b"Intro")

    def test_color_codes_and_extension(self):
        raw = b"\x1b[1;33mWarning:\x1b[0m \x1b[33mCouldn't play movie: opening.avi. Movie playback is not implemented (yet).\x1b[0m\n"
        self.assertEqual(video.parse_line(raw), b"opening.avi")

    def test_name_with_dot_and_space(self):
        self.assertEqual(video.parse_line(LINE % b"Ch. 1 end"), b"Ch. 1 end")

    def test_platform_variant(self):
        raw = b"Couldn't play movie: X. Movie playback not supported on this platform.\n"
        self.assertEqual(video.parse_line(raw), b"X")

    def test_other_lines_ignored(self):
        for raw in (b"Warning: Sound a: Format not supported\n", b"Info: Couldn't play something\n", b""):
            self.assertIsNone(video.parse_line(raw))


class MovieIndexTests(Base):
    def setUp(self):
        super().setUp()
        self.game = rm2k3(self.base / "G", movies=0)
        self.movie = self.game / "movie"  # lower-case folder on purpose
        self.movie.mkdir()
        (self.movie / "Intro.AVI").write_bytes(b"x" * 20000)
        (self.movie / "ending.mpg").write_bytes(b"x" * 20000)
        (self.movie / "notes.txt").write_text("hi")
        (self.base / "secret.avi").write_bytes(b"x")

    def test_case_extension_and_stem(self):
        idx = video.MovieIndex(self.game)
        self.assertEqual(idx.resolve(b"intro").name, "Intro.AVI")
        self.assertEqual(idx.resolve(b"INTRO.avi").name, "Intro.AVI")
        self.assertEqual(idx.resolve(b"Ending").name, "ending.mpg")

    def test_unknown_and_empty(self):
        idx = video.MovieIndex(self.game)
        self.assertIsNone(idx.resolve(b"nothing"))
        self.assertIsNone(idx.resolve(b"  "))

    def test_never_leaves_the_movie_folder(self):
        idx = video.MovieIndex(self.game)
        self.assertIsNone(idx.resolve(b"../secret"))
        self.assertEqual(idx.resolve(b"..\\..\\intro").name, "Intro.AVI")  # only the last part counts
        self.assertEqual(idx.resolve(b"/etc/../intro").parent, self.movie)

    def test_new_file_is_found_after_refresh(self):
        idx = video.MovieIndex(self.game)
        (self.movie / "late.avi").write_bytes(b"x" * 20000)
        self.assertEqual(idx.resolve(b"late").name, "late.avi")

    def test_shift_jis_name_with_utf8_file(self):
        name = "オープニング"
        (self.movie / f"{name}.avi").write_bytes(b"x" * 20000)
        idx = video.MovieIndex(self.game)
        self.assertEqual(idx.resolve(name.encode("cp932"), "932").name, f"{name}.avi")
        self.assertEqual(idx.resolve(name.encode("utf-8")).name, f"{name}.avi")

    def test_raw_bytes_name_on_disk(self):
        raw = "オープ".encode("cp932")
        try:
            (self.movie / (os.fsdecode(raw) + ".avi")).write_bytes(b"x" * 20000)
        except OSError:
            self.skipTest("filesystem refuses raw byte names")
        idx = video.MovieIndex(self.game)
        self.assertIsNotNone(idx.resolve(raw))

    def test_no_movie_folder(self):
        other = rm2k3(self.base / "H", movies=0)
        self.assertIsNone(video.MovieIndex(other).resolve(b"intro"))


class ProbeTests(Base):
    def test_stub_player_has_no_video(self):
        exe = fake_player(self.base / "p1", extra="Movie playback is not implemented (yet).")
        cap = video.probe_player(exe)
        self.assertFalse(cap.native_video)
        self.assertTrue(cap.stub)
        self.assertEqual(cap.version, "0.8.1.1")

    def test_stub_player_even_when_ffmpeg_is_linked(self):
        exe = fake_player(self.base / "p2", extra="libavcodec.so.60 Movie playback is not implemented")
        cap = video.probe_player(exe)
        self.assertTrue(cap.links_ffmpeg)
        self.assertFalse(cap.native_video)

    def test_ffmpeg_without_stub_is_native(self):
        exe = fake_player(self.base / "p3", version="0.9.0", extra="libavcodec.so.61 libavformat.so.61")
        cap = video.probe_player(exe)
        self.assertTrue(cap.native_video)
        self.assertIn("YES", cap.summary())

    def test_plain_player(self):
        cap = video.probe_player(fake_player(self.base / "p4"))
        self.assertFalse(cap.native_video)
        self.assertFalse(cap.links_ffmpeg)
        self.assertTrue(cap.notes)

    def test_marker_split_across_read_blocks(self):
        exe = self.base / "big"
        exe.write_bytes(b"a" * 1000 + b"libavcodec.so" + b"b" * 1000)
        self.assertEqual(video.scan_binary(exe, (b"libavcodec.so",), chunk=1010), {b"libavcodec.so"})

    def test_missing_flatpak_and_unreadable(self):
        self.assertEqual(video.probe_player(None).kind, "missing")
        fp = easy_backend.Flatpak("/usr/bin/flatpak", "0.8.1.1")
        cap = video.probe_player(fp)
        self.assertEqual((cap.kind, cap.native_video, cap.version), ("flatpak", False, "0.8.1.1"))
        self.assertFalse(video.probe_player("/nonexistent/player").native_video)


class ProcessTreeTests(unittest.TestCase):
    def test_descendants_parents_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            for pid, name, ppid in ((10, "flatpak", 1), (11, "bwrap) (x", 10), (12, "game", 11), (13, "other", 1)):
                d = Path(tmp) / str(pid)
                d.mkdir()
                (d / "stat").write_text(f"{pid} ({name}) S {ppid} 0 0 0\n")
            (Path(tmp) / "self").mkdir()
            self.assertEqual(video.process_tree(10, tmp), [10, 11, 12])
            self.assertEqual(video.process_tree(99, tmp), [99])

    def test_unreadable_proc(self):
        self.assertEqual(video.process_tree(5, "/nonexistent-proc"), [5])


class CommandTests(Base):
    def test_mpv_command(self):
        cmd = video.build_command(video.ExtPlayer("mpv", "/usr/bin/mpv"), Path("/g/Movie/a.avi"), self.cfg)
        self.assertEqual(cmd[0], "/usr/bin/mpv")
        self.assertIn("--fullscreen", cmd)
        self.assertIn("--no-config", cmd)
        self.assertIn("--volume=100", cmd)
        self.assertEqual(cmd[-2:], ["--", "/g/Movie/a.avi"])
        conf = Path(next(a for a in cmd if a.startswith("--input-conf=")).split("=", 1)[1])
        self.assertIn("ESC quit", conf.read_text())
        self.assertTrue(str(conf).startswith(str(self.cache)))

    def test_no_skip_and_windowed(self):
        cfg = config.validate({"video": {"allow_skip": False, "fullscreen": False, "volume": 40}})
        cmd = video.build_command(video.ExtPlayer("mpv", "/m"), Path("/a.avi"), cfg)
        self.assertNotIn("--fullscreen", cmd)
        self.assertIn("--volume=40", cmd)
        conf = Path(next(a for a in cmd if a.startswith("--input-conf=")).split("=", 1)[1])
        self.assertEqual(conf.read_text(), "")

    def test_ffplay_command(self):
        cmd = video.build_command(video.ExtPlayer("ffplay", "/f"), Path("/a.avi"), self.cfg)
        self.assertIn("-autoexit", cmd)
        self.assertIn("-fs", cmd)
        self.assertEqual(cmd[-2:], ["-i", "/a.avi"])

    def test_find_player_order_and_preference(self):
        bin_ = self.base / "bin"
        script(bin_ / "mpv", "exit 0")
        script(bin_ / "ffplay", "exit 0")
        with patch.dict(os.environ, {"PATH": str(bin_)}):
            self.assertEqual(video.find_external_player(self.cfg).kind, "mpv")
            cfg = config.validate({"video": {"player": "ffplay"}})
            self.assertEqual(video.find_external_player(cfg).kind, "ffplay")
            manual = script(self.base / "custom" / "my-ffplay", "exit 0")
            cfg = config.validate({"video": {"player_path": str(manual)}})
            self.assertEqual(video.find_external_player(cfg).kind, "ffplay")
            cfg = config.validate({"video": {"player_path": "/nonexistent"}})
            self.assertIsNone(video.find_external_player(cfg))
        with patch.dict(os.environ, {"PATH": str(self.base / "empty")}):
            self.assertIsNone(video.find_external_player(self.cfg))

    def test_ffplay_next_to_configured_ffmpeg(self):
        script(self.base / "ff" / "ffplay", "exit 0")
        cfg = config.validate({"runner_paths": {"ffmpeg": str(self.base / "ff" / "ffmpeg")}})
        with patch.dict(os.environ, {"PATH": str(self.base / "empty")}):
            self.assertEqual(video.find_external_player(cfg).kind, "ffplay")


class FakeProc:
    def __init__(self, out=b"", err=b"", code=0, exc=None):
        self.returncode, self.out, self.err, self.exc, self.killed = code, out, err, exc, False

    def communicate(self, timeout=None):
        if self.exc:
            exc, self.exc = self.exc, None
            raise exc
        return self.out, self.err

    def kill(self):
        self.killed = True


class PlayFileTests(Base):
    P = video.ExtPlayer("mpv", "/m")

    def test_ok(self):
        r = video.play_file(self.P, Path("/a.avi"), self.cfg, lambda *a, **k: FakeProc())
        self.assertTrue(r.played)

    def test_failure_reports_last_stderr_line(self):
        r = video.play_file(self.P, Path("/a.avi"), self.cfg,
                            lambda *a, **k: FakeProc(err=b"warn\nFailed to open\n", code=2))
        self.assertFalse(r.played)
        self.assertIn("code 2", r.reason)
        self.assertIn("Failed to open", r.reason)

    def test_cannot_start(self):
        def boom(*a, **k):
            raise FileNotFoundError("mpv")
        r = video.play_file(self.P, Path("/a.avi"), self.cfg, boom)
        self.assertFalse(r.played)
        self.assertIn("could not start", r.reason)

    def test_timeout_kills_the_player(self):
        proc = FakeProc(exc=subprocess.TimeoutExpired("mpv", 1))
        r = video.play_file(self.P, Path("/a.avi"), self.cfg, lambda *a, **k: proc)
        self.assertFalse(r.played)
        self.assertTrue(proc.killed)
        self.assertIn("timed out", r.reason)


class BridgeUnit(Base):
    """Freeze/thaw bookkeeping with injected signals."""

    def make(self, cfg=None, popen=None, alive=True):
        self.game = rm2k3(self.base / "G", movies=0)
        (self.game / "Movie").mkdir(exist_ok=True)
        (self.game / "Movie" / "intro.avi").write_bytes(b"x" * 20000)
        self.sent = []
        self.logs = []
        b = video.Bridge(self.game, cfg or self.cfg, video.ExtPlayer("mpv", "/m"), self.logs.append,
                         gid="g1", kill=lambda pid, sig: self.sent.append((pid, sig)),
                         tree=lambda pid: [pid, pid + 1], popen=popen or (lambda *a, **k: FakeProc()))
        b.attach(SimpleNamespace(pid=100, poll=lambda: None if alive else 0))
        return b

    def test_freeze_play_thaw_in_order(self):
        b = self.make()
        b.on_line(LINE % b"Intro")
        self.assertEqual(self.sent[:2], [(100, signal.SIGSTOP), (101, signal.SIGSTOP)])
        self.assertEqual(sorted(self.sent[2:]), sorted([(100, signal.SIGCONT), (101, signal.SIGCONT)]))
        self.assertEqual(b.stats["played"], 1)
        self.assertEqual(b.frozen, [])
        self.assertTrue(any("game resumed" in m for m in self.logs))

    def test_missing_file_never_freezes(self):
        b = self.make()
        b.on_line(LINE % b"nope")
        self.assertEqual(self.sent, [])
        self.assertEqual(b.stats["missing"], 1)

    def test_unrelated_lines_do_nothing(self):
        b = self.make()
        b.on_line(b"Warning: Sound x: Format not supported\n")
        self.assertEqual((self.sent, b.stats["requested"]), ([], 0))

    def test_pause_none_leaves_game_running(self):
        b = self.make(config.validate({"video": {"pause_game": "none"}}))
        b.on_line(LINE % b"intro")
        self.assertEqual(self.sent, [])
        self.assertEqual(b.stats["played"], 1)

    def test_player_failure_still_thaws(self):
        b = self.make(popen=lambda *a, **k: FakeProc(code=1, err=b"boom"))
        b.on_line(LINE % b"intro")
        self.assertEqual(b.stats["failed"], 1)
        self.assertEqual(len([s for s in self.sent if s[1] == signal.SIGCONT]), 2)

    def test_unexpected_error_still_thaws_and_is_contained(self):
        def boom(*a, **k):
            raise RuntimeError("kaboom")
        b = self.make(popen=boom)
        b.on_line(LINE % b"intro")
        self.assertEqual(b.stats["failed"], 1)
        self.assertEqual(len([s for s in self.sent if s[1] == signal.SIGCONT]), 2)

    def test_terminate_during_playback_thaws_then_propagates(self):
        def terminated(*a, **k):
            raise video._Terminated(signal.SIGTERM)
        b = self.make(popen=terminated)
        with self.assertRaises(video._Terminated):
            b.on_line(LINE % b"intro")
        self.assertEqual(len([s for s in self.sent if s[1] == signal.SIGCONT]), 2)
        self.assertEqual(signal.getsignal(signal.SIGTERM), signal.SIG_DFL)

    def test_sigterm_handler_is_installed_only_while_playing(self):
        seen = {}

        def popen(*a, **k):
            seen["during"] = signal.getsignal(signal.SIGTERM)
            return FakeProc()
        before = signal.getsignal(signal.SIGTERM)
        b = self.make(popen=popen)
        b.on_line(LINE % b"intro")
        self.assertNotEqual(seen["during"], before)
        self.assertEqual(signal.getsignal(signal.SIGTERM), before)

    def test_dead_game_is_not_signalled(self):
        b = self.make(alive=False)
        b.on_line(LINE % b"intro")
        self.assertEqual(self.sent, [])

    def test_close_is_a_safety_net(self):
        b = self.make()
        b.frozen = [100, 101]
        b.close()
        self.assertEqual(len(self.sent), 2)
        b.close()
        self.assertEqual(len(self.sent), 2)

    def test_gone_process_errors_are_ignored(self):
        b = self.make()

        def gone(pid, sig):
            raise ProcessLookupError()
        b.kill = gone
        b.on_line(LINE % b"intro")
        self.assertEqual(b.stats["played"], 1)

    def test_refocus_uses_hyprctl_only_under_hyprland(self):
        b = self.make()
        calls = []
        with patch.object(video.shutil, "which", return_value="/usr/bin/hyprctl"), \
                patch.object(video.subprocess, "run", side_effect=lambda *a, **k: calls.append(a[0])):
            with patch.dict(os.environ, {}, clear=True):
                b.on_line(LINE % b"intro")
            self.assertEqual(calls, [])
            with patch.dict(os.environ, {"HYPRLAND_INSTANCE_SIGNATURE": "x"}):
                b.on_line(LINE % b"intro")
        self.assertEqual(calls[0], ["/usr/bin/hyprctl", "dispatch", "focuswindow", "pid:100"])
        cfg = config.validate({"video": {"refocus": False}})
        calls.clear()
        b = self.make(cfg)
        with patch.object(video.shutil, "which", return_value="/usr/bin/hyprctl"), \
                patch.object(video.subprocess, "run", side_effect=lambda *a, **k: calls.append(a[0])), \
                patch.dict(os.environ, {"HYPRLAND_INSTANCE_SIGNATURE": "x"}):
            b.on_line(LINE % b"intro")
        self.assertEqual(calls, [])


GAME_SCRIPT = textwrap.dedent('''
    import sys, time
    ticks = open(sys.argv[1], "ab", buffering=0)
    sys.stderr.write("Warning: Couldn't play movie: Intro. Movie playback is not implemented (yet).\\n")
    sys.stderr.flush()
    end = time.time() + 4
    while time.time() < end:
        ticks.write(b".")
        time.sleep(0.02)
        if len(sys.argv) > 2 and __import__("os").path.exists(sys.argv[2]):
            break
    sys.stderr.write("game finished\\n")
''')

# Fake mpv: records its arguments and whether the game kept ticking while it ran.
MPV_SCRIPT = textwrap.dedent('''
    import os, sys, time
    out = os.environ["FAKE_OUT"]
    ticks = os.environ["FAKE_TICKS"]
    size = lambda: os.path.getsize(ticks)
    first = size()
    time.sleep(0.4)
    second = size()
    open(out, "w").write("frozen=%s args=%s" % (first == second, " ".join(sys.argv[1:])))
    open(os.environ["FAKE_DONE"], "w").write("1")
''')


class BridgeIntegration(Base):
    """Real processes and real signals: a fake game prints the warning and
    keeps ticking; a fake mpv checks that the ticking stopped."""

    def test_game_is_really_frozen_during_playback_and_resumes(self):
        game = rm2k3(self.base / "G", movies=1)
        (game / "Movie" / "Intro.avi").write_bytes(b"x" * 20000)
        ticks = self.base / "ticks"
        out = self.base / "mpv.out"
        done = self.base / "done"
        ticks.write_bytes(b"")
        gscript = self.base / "game.py"
        gscript.write_text(GAME_SCRIPT)
        mpv = script(self.base / "bin" / "mpv", MPV_SCRIPT.replace("\n    ", "\n"), sys.executable and f"#!{sys.executable}")
        logs = []
        env = {**os.environ, "FAKE_OUT": str(out), "FAKE_TICKS": str(ticks), "FAKE_DONE": str(done)}
        bridge = video.Bridge(game, self.cfg, video.ExtPlayer("mpv", str(mpv)), logs.append, gid="it",
                              popen=lambda cmd, **kw: subprocess.Popen(cmd, env=env, **kw))
        proc = subprocess.Popen([sys.executable, str(gscript), str(ticks), str(done)],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        bridge.attach(proc)
        with tempfile.TemporaryFile() as sink, io.TextIOWrapper(sink, write_through=True) as fh:
            easy_backend.monitor(proc, fh, "it", logs.append, warn=False, hook=bridge.on_line)
        self.assertEqual(proc.wait(timeout=10), 0)
        result = out.read_text()
        self.assertIn("frozen=True", result, logs)
        self.assertIn("--fullscreen", result)
        self.assertIn("Intro.avi", result)
        self.assertEqual(bridge.stats["played"], 1, logs)
        # The game ticked again after being resumed (the done file stops it early).
        self.assertGreater(ticks.stat().st_size, 0)

    def test_hook_errors_do_not_stop_the_output_loop(self):
        proc = subprocess.Popen([sys.executable, "-c", "print('a'); print('b')"],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        logs, seen = [], []

        def hook(line):
            seen.append(line)
            raise RuntimeError("bad hook")
        with tempfile.TemporaryFile() as sink, io.TextIOWrapper(sink, write_through=True) as fh:
            easy_backend.monitor(proc, fh, "g", logs.append, hook=hook)
        proc.wait()
        self.assertEqual(len(seen), 2)
        self.assertEqual(len(logs), 2)


class ConfigTests(unittest.TestCase):
    def test_defaults_and_roundtrip(self):
        cfg = config.validate({})
        self.assertTrue(cfg["video"]["bridge"])
        self.assertEqual(cfg["video"]["pause_game"], "stop")
        self.assertFalse(cfg["video"]["managed"]["accepted"])
        self.assertEqual(cfg, config.validate(cfg))

    def test_rejects_bad_values(self):
        for bad in ({"volume": 101}, {"timeout": 1}, {"player": "vlc"}, {"pause_game": "kill"},
                    {"bridge": "yes"}):
            with self.assertRaises(ValueError, msg=bad):
                config.validate({"video": bad})


class SetupTests(Base):
    def game(self):
        return SimpleNamespace(gid="g1", path=str(self.base / "G"), engine="rm2k3",
                               has_movies=True, runner_override="")

    def test_disabled(self):
        logs = []
        cfg = config.validate({"video": {"bridge": False}})
        self.assertIsNone(video.setup(self.game(), cfg, None, logs.append))
        self.assertTrue(any("disabled" in m for m in logs))

    def test_no_external_player_is_logged_with_a_fix(self):
        logs = []
        with patch.dict(os.environ, {"PATH": str(self.base / "empty")}):
            self.assertIsNone(video.setup(self.game(), self.cfg, fake_player(self.base / "p"), logs.append))
        self.assertTrue(any("install mpv" in m for m in logs))

    def test_native_player_needs_no_bridge(self):
        logs = []
        exe = fake_player(self.base / "p", version="0.9.0", extra="libavcodec.so libavformat.so")
        self.assertIsNone(video.setup(self.game(), self.cfg, exe, logs.append))
        self.assertTrue(any("decodes video itself" in m for m in logs))

    def test_bridge_is_created(self):
        script(self.base / "bin" / "mpv", "exit 0")
        logs = []
        with patch.dict(os.environ, {"PATH": str(self.base / "bin")}):
            bridge = video.setup(self.game(), self.cfg, fake_player(self.base / "p"), logs.append)
        self.assertIsInstance(bridge, video.Bridge)
        self.assertTrue(any("bridge active via mpv" in m for m in logs))


class ManagedTests(Base):
    def archive(self, exe_text, name="easyrpg-video.tar.gz", extra=None):
        src = self.base / "src"
        src.mkdir(exist_ok=True)
        exe = fake_player(src / "easyrpg-player", version="0.9.0", extra=exe_text)
        arc = self.base / name
        with tarfile.open(arc, "w:gz") as tf:
            tf.add(exe, arcname="pkg/easyrpg-player")
            for member, data in (extra or []):
                tf.addfile(member, data)
        return arc, hashlib.sha256(arc.read_bytes()).hexdigest()

    def cfg_for(self, digest, url="https://example.invalid/easyrpg-video.tar.gz", accepted=True):
        return config.validate({"video": {"managed": {"url": url, "sha256": digest, "accepted": accepted}}})

    def fetch(self, cfg, arc):
        logs = []

        def download(url, dest):
            dest.write_bytes(arc.read_bytes())
            return True
        return video.fetch_managed(cfg, logs.append, download), logs

    def test_nothing_configured_downloads_nothing(self):
        def never(url, dest):
            raise AssertionError("must not download")
        logs = []
        self.assertIsNone(video.fetch_managed(self.cfg, logs.append, never))
        self.assertTrue(logs)

    def test_refuses_without_acceptance_https_or_digest(self):
        arc, digest = self.archive("libavcodec.so libavformat.so")

        def never(url, dest):
            raise AssertionError("must not download")
        for cfg in (self.cfg_for(digest, accepted=False),
                    self.cfg_for(digest, url="http://example.invalid/a.tar.gz"),
                    self.cfg_for("abc")):
            self.assertIsNone(video.fetch_managed(cfg, lambda m: None, never))

    def test_verified_install_and_use(self):
        arc, digest = self.archive("libavcodec.so libavformat.so")
        exe, logs = self.fetch(self.cfg_for(digest), arc)
        self.assertIsNotNone(exe, logs)
        self.assertTrue(exe.is_relative_to(self.runners / "easyrpg-video"))
        got, note = video.managed_player(self.cfg)
        self.assertEqual(got, exe)
        self.assertIn("verified", note)
        # the archive stays in the cache and can be cleared
        self.assertTrue(any((self.cache / "video" / "downloads").iterdir()))
        game = SimpleNamespace(gid="g", engine="rm2k3", has_movies=True, runner_override="")
        avail = video.with_managed({"easyrpg": "/usr/bin/easyrpg-player"}, game, self.cfg, lambda m: None)
        self.assertEqual(avail["easyrpg"], exe)
        no_movies = SimpleNamespace(gid="g", engine="rm2k3", has_movies=False, runner_override="")
        self.assertEqual(video.with_managed({"easyrpg": "x"}, no_movies, self.cfg, lambda m: None)["easyrpg"], "x")
        other = SimpleNamespace(gid="g", engine="rmxp", has_movies=True, runner_override="")
        self.assertEqual(video.with_managed({"easyrpg": "x"}, other, self.cfg, lambda m: None)["easyrpg"], "x")
        off = config.validate({"video": {"use_managed": False}})
        self.assertEqual(video.with_managed({"easyrpg": "x"}, game, off, lambda m: None)["easyrpg"], "x")

    def test_tampered_binary_is_refused(self):
        arc, digest = self.archive("libavcodec.so libavformat.so")
        exe, _ = self.fetch(self.cfg_for(digest), arc)
        exe.write_text(exe.read_text() + "\n# tampered\n")
        got, note = video.managed_player(self.cfg)
        self.assertIsNone(got)
        self.assertIn("integrity", note)
        logs = []
        game = SimpleNamespace(gid="g", engine="rm2k3", has_movies=True, runner_override="")
        self.assertEqual(video.with_managed({"easyrpg": "x"}, game, self.cfg, logs.append)["easyrpg"], "x")
        self.assertTrue(any("integrity" in m for m in logs))

    def test_wrong_checksum_installs_nothing(self):
        arc, _ = self.archive("libavcodec.so libavformat.so")
        exe, logs = self.fetch(self.cfg_for("0" * 64), arc)
        self.assertIsNone(exe)
        self.assertTrue(any("mismatch" in m for m in logs))
        self.assertFalse((self.runners / "easyrpg-video").exists())
        self.assertFalse(any((self.cache / "video" / "downloads").iterdir()))

    def test_build_without_video_is_not_installed(self):
        arc, digest = self.archive("Movie playback is not implemented")
        exe, logs = self.fetch(self.cfg_for(digest), arc)
        self.assertIsNone(exe)
        self.assertTrue(any("no video support" in m for m in logs))
        self.assertFalse((self.runners / "easyrpg-video").exists())
        self.assertEqual([p for p in self.runners.iterdir()], [])

    def test_hand_installed_build_is_allowed_but_flagged(self):
        fake_player(self.runners / "easyrpg-video" / "easyrpg-player", "0.9.0", "libavcodec.so libavformat.so")
        got, note = video.managed_player(self.cfg)
        self.assertIsNotNone(got)
        self.assertIn("not verified", note)

    def test_hand_installed_stub_build_is_ignored(self):
        fake_player(self.runners / "easyrpg-video" / "easyrpg-player", "0.8.1.1", "Movie playback is not implemented")
        self.assertIsNone(video.managed_player(self.cfg)[0])

    def test_path_traversal_archive_is_rejected(self):
        info = tarfile.TarInfo("../evil")
        data = io.BytesIO(b"evil")
        info.size = 4
        arc, digest = self.archive("libavcodec.so libavformat.so", extra=[(info, data)])
        exe, logs = self.fetch(self.cfg_for(digest), arc)
        self.assertIsNone(exe)
        self.assertTrue(any("unsafe" in m for m in logs))
        self.assertFalse((self.runners.parent / "evil").exists())

    def test_symlink_escape_is_rejected(self):
        info = tarfile.TarInfo("pkg/link")
        info.type = tarfile.SYMTYPE
        info.linkname = "../../../../etc"
        arc, digest = self.archive("libavcodec.so libavformat.so", extra=[(info, None)])
        exe, logs = self.fetch(self.cfg_for(digest), arc)
        self.assertIsNone(exe)

    def test_clear_cache(self):
        arc, digest = self.archive("libavcodec.so libavformat.so")
        self.fetch(self.cfg_for(digest), arc)
        video._input_conf(True)
        removed = video.clear_cache()
        self.assertEqual(removed, [str(self.cache / "video")])
        self.assertTrue((self.runners / "easyrpg-video").exists())
        removed = video.clear_cache(runner=True)
        self.assertEqual(removed, [str(self.runners / "easyrpg-video")])
        self.assertEqual(video.clear_cache(runner=True), [])


class CliTests(Base):
    def run_cli(self, fn, args, cfg=None):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                patch.object(cli.provision, "report", return_value={"easyrpg": None}):
            code = fn(SimpleNamespace(**args), cfg or self.cfg)
        return code, out.getvalue(), err.getvalue()

    def test_status_names_the_missing_piece(self):
        with patch.dict(os.environ, {"PATH": str(self.base / "empty")}):
            code, out, _ = self.run_cli(cli.cmd_video, {"action": "status", "path": None, "runner": False})
        self.assertEqual(code, 0)
        self.assertIn("Cutscenes", out)
        self.assertIn("EasyRPG Player not found", out)
        self.assertIn("install: sudo pacman -S mpv", out)

    def test_status_with_stub_player_and_mpv(self):
        script(self.base / "bin" / "mpv", "exit 0")
        exe = fake_player(self.base / "p", extra="Movie playback is not implemented")
        out = io.StringIO()
        with patch.dict(os.environ, {"PATH": str(self.base / "bin")}), contextlib.redirect_stdout(out):
            for line in video.doctor_lines(self.cfg, exe):
                print(line)
        text = out.getvalue()
        self.assertIn("native video no", text)
        self.assertIn("bridge via mpv", text)
        self.assertIn("frozen", text)

    def test_status_native(self):
        exe = fake_player(self.base / "p", "0.9.0", "libavcodec.so libavformat.so")
        text = "\n".join(video.doctor_lines(self.cfg, exe))
        self.assertIn("native decoding", text)

    def test_clear_cache_command(self):
        video._input_conf(True)
        code, out, _ = self.run_cli(cli.cmd_video, {"action": "clear-cache", "path": None, "runner": False})
        self.assertEqual(code, 0)
        self.assertIn("removed", out)
        self.assertFalse((self.cache / "video").exists())

    def test_play_command(self):
        movie = self.base / "a.avi"
        movie.write_bytes(b"x")
        code, _, err = self.run_cli(cli.cmd_video, {"action": "play", "path": None, "runner": False})
        self.assertEqual(code, 2)
        script(self.base / "bin" / "mpv", "exit 0")
        with patch.dict(os.environ, {"PATH": str(self.base / "bin")}):
            code, out, _ = self.run_cli(cli.cmd_video, {"action": "play", "path": str(movie), "runner": False})
        self.assertEqual(code, 0)
        self.assertIn("mpv: ok", out)
        with patch.dict(os.environ, {"PATH": str(self.base / "none")}):
            code, _, err = self.run_cli(cli.cmd_video, {"action": "play", "path": str(movie), "runner": False})
        self.assertEqual(code, 1)

    def test_main_routes_the_video_subcommand(self):
        out = io.StringIO()
        with patch.object(cli.config, "load", return_value=self.cfg), \
                patch.object(cli.provision, "report", return_value={"easyrpg": None}), \
                patch.dict(os.environ, {"PATH": str(self.base / "empty")}), \
                contextlib.redirect_stdout(out):
            code = cli.main(["video", "status"])
        self.assertEqual(code, 0)
        self.assertIn("Cutscenes", out.getvalue())


class LauncherEndToEnd(Base):
    """launcher.run with a fake EasyRPG Player and a fake mpv on PATH."""

    PLAYER = textwrap.dedent('''
        import os, sys, time
        if "--version" in sys.argv:
            print("EasyRPG Player 0.8.1.1"); sys.exit(0)
        # Movie playback is not implemented
        open(os.environ["FAKE_TICKS"], "wb").close()
        sys.stderr.write("Warning: Couldn't play movie: Intro. Movie playback is not implemented (yet).\\n")
        sys.stderr.flush()
        end = time.time() + 3
        while time.time() < end and not os.path.exists(os.environ["FAKE_DONE"]):
            open(os.environ["FAKE_TICKS"], "ab").write(b".")
            time.sleep(0.02)
        sys.stderr.write("after-movie\\n")
    ''')

    def make_game(self, movies=True):
        root = rm2k3(self.base / "Games" / "Demo", movies=0)
        if movies:
            (root / "Movie").mkdir(exist_ok=True)
            (root / "Movie" / "Intro.avi").write_bytes(b"x" * 20000)
        return library.Game(gid="e2e", path=str(root), name="Demo", engine="rm2k3",
                            has_movies=movies, movie_count=int(movies))

    def run_game(self, game, cfg=None, with_mpv=True):
        bin_ = self.base / "bin"
        script(bin_ / "easyrpg-player", self.PLAYER, f"#!{sys.executable}")
        if with_mpv:
            script(bin_ / "mpv", MPV_SCRIPT.replace("\n    ", "\n"), f"#!{sys.executable}")
        log = self.base / "run.log"
        env = {"PATH": str(bin_), "HOME": str(self.base), "FAKE_OUT": str(self.base / "mpv.out"),
               "FAKE_TICKS": str(self.base / "ticks"), "FAKE_DONE": str(self.base / "done")}
        stack = contextlib.ExitStack()
        with stack:
            stack.enter_context(patch.dict(os.environ, env, clear=True))
            stack.enter_context(patch.object(config, "LOG_FILE", log))
            stack.enter_context(patch.object(config, "STATE_DIR", self.base / "state"))
            stack.enter_context(patch.object(config, "RTP_DIR", self.base / "rtp"))
            stack.enter_context(patch.object(config, "DATA_DIR", self.base / "data"))
            stack.enter_context(patch.object(provision, "rtp_dirs", return_value={}))
            code = launcher.run(game, cfg or self.cfg, wait=True)
        return code, log.read_text()

    def test_cutscene_plays_while_game_waits(self):
        code, log = self.run_game(self.make_game())
        self.assertEqual(code, 0, log)
        result = (self.base / "mpv.out").read_text()
        self.assertIn("frozen=True", result, log)
        self.assertIn("Intro.avi", result)
        self.assertIn("bridge active via mpv", log)
        self.assertIn("1 Play Movie command(s), 1 played", log)
        self.assertIn("after-movie", log)  # the game continued after the cutscene

    def test_pause_none_lets_the_game_run_behind_the_video(self):
        cfg = config.validate({"video": {"pause_game": "none"}})
        code, log = self.run_game(self.make_game(), cfg)
        self.assertEqual(code, 0, log)
        self.assertIn("frozen=False", (self.base / "mpv.out").read_text())

    def test_without_a_video_player_the_game_still_runs(self):
        code, log = self.run_game(self.make_game(), with_mpv=False)
        self.assertEqual(code, 0, log)
        self.assertIn("no external video player", log)
        self.assertFalse((self.base / "mpv.out").exists())
        self.assertIn("after-movie", log)

    def test_bridge_off_matches_previous_behaviour(self):
        cfg = config.validate({"video": {"bridge": False}})
        code, log = self.run_game(self.make_game(), cfg)
        self.assertEqual(code, 0, log)
        self.assertFalse((self.base / "mpv.out").exists())
        self.assertIn("Couldn't play movie", log)  # the Player output is still logged

    def test_game_without_movies_is_untouched(self):
        code, log = self.run_game(self.make_game(movies=False))
        self.assertEqual(code, 0, log)
        self.assertNotIn("movies:", log)
        self.assertFalse((self.base / "mpv.out").exists())


if __name__ == "__main__":
    unittest.main()
