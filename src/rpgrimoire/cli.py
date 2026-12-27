"""Command line interface: rpgrimoire --help"""
import argparse
import codecs
import json
import os
import re
import sys
import time
import warnings
from pathlib import Path

from . import (__version__, casefix, config, covers, detect, launcher,
               library, movies, provision, video)

RUNNER_CHOICES = ("easyrpg", "mkxpz", "nwjs", "nwjs_mv", "wine")


def _resolve_indexed_game(games, needle):
    """Return (game, ambiguous).

    Unlike library.find(), this never guesses: a prefix or partial name
    that matches more than one game returns the candidates instead of
    the first hit. Commands that write to the index use this.
    """
    low = needle.casefold()

    exact_ids = [g for g in games if g.gid.casefold() == low]
    if exact_ids:
        return exact_ids[0], []

    id_prefixes = [g for g in games if g.gid.casefold().startswith(low)]
    if len(id_prefixes) == 1:
        return id_prefixes[0], []
    if len(id_prefixes) > 1:
        return None, id_prefixes

    exact_names = [g for g in games if g.name.casefold() == low]
    if len(exact_names) == 1:
        return exact_names[0], []
    if len(exact_names) > 1:
        return None, exact_names

    partial_names = [g for g in games if low in g.name.casefold()]
    if len(partial_names) == 1:
        return partial_names[0], []
    if len(partial_names) > 1:
        return None, partial_names

    return None, []


def _select_indexed_game(games, needle):
    game, ambiguous = _resolve_indexed_game(games, needle)
    if game is not None:
        return game
    if ambiguous:
        print("ambiguous game:", needle)
        for candidate in sorted(
                ambiguous, key=lambda g: (g.name.casefold(), g.gid)):
            print(f"  {candidate.gid}  {candidate.name}")
    else:
        print("game not found:", needle)
        print("  run './rpgrimoire list' to see the games, or './rpgrimoire scan' to refresh the library")
    return None


def _missing_folder(game):
    """A message when the folder of an indexed game cannot be used, else ""."""
    path = Path(game.path)
    try:
        if not path.is_dir():
            return (f"the folder of '{game.title}' was not found: {game.path}\n"
                    "  It was moved or deleted, or its disk is not mounted. Mount the disk, "
                    "or run './rpgrimoire scan' after moving it, "
                    "to update the library (saves and settings are not touched).")
        if not os.access(path, os.R_OK | os.X_OK):
            return (f"the folder of '{game.title}' cannot be read: {game.path}\n"
                    "  Check its permissions (for example: chmod -R u+rX <folder>).")
    except OSError as exc:
        return f"the folder of '{game.title}' cannot be checked: {game.path}: {exc.strerror or exc}"
    return ""


def cmd_set_runner(args, cfg):
    games = library.load_index()
    game = _select_indexed_game(games, args.target)
    if game is None:
        return 1
    previous = game.runner_override or "automatic"
    game.runner_override = args.runner
    library.save_index(games)
    print(f"{game.gid}  {game.name}: runner override "
          f"{previous} -> {args.runner}")
    return 0


def cmd_clear_runner(args, cfg):
    games = library.load_index()
    game = _select_indexed_game(games, args.target)
    if game is None:
        return 1
    previous = game.runner_override or "automatic"
    game.runner_override = ""
    library.save_index(games)
    print(f"{game.gid}  {game.name}: runner override "
          f"{previous} -> automatic")
    return 0


def _folder_exists(path):
    try:
        return Path(path).is_dir()
    except OSError:
        return False


def cmd_list(args, cfg, games=None):
    games = games if games is not None else library.load_index()
    if getattr(args, "json", False):
        print(json.dumps([g.to_dict() for g in games], indent=2,
                         ensure_ascii=False))
        return 0
    if not games:
        print("library is empty; run './rpgrimoire scan'")
        return 0
    w = max(len(g.name) for g in games)
    for g in games:
        mv = f"  video x{g.movie_count}" if g.has_movies else ""
        conf = "" if g.confidence == "high" else f" [{g.confidence}]"
        override = (f"  override={g.runner_override}"
                    if g.runner_override else "")
        gone = "  [folder missing]" if not _folder_exists(g.path) else ""
        print(f"{g.gid}  {g.name:<{w}}  "
              f"{g.label}{conf}{override}{mv}{gone}")
    return 0


def _library_path_problems(cfg):
    out = []
    for raw in cfg["library_paths"]:
        folder = Path(raw).expanduser()
        try:
            if not folder.is_dir():
                out.append(f"library folder not found: {raw} (moved, deleted or disk not "
                           "mounted); games indexed from it are kept")
            elif not os.access(folder, os.R_OK | os.X_OK):
                out.append(f"library folder cannot be read: {raw} (check its permissions); "
                           "games indexed from it are kept")
        except OSError as exc:
            out.append(f"library folder cannot be checked: {raw}: {exc.strerror or exc}")
    return out


def cmd_scan(args, cfg):
    for problem in _library_path_problems(cfg):
        print(f"rpgrimoire: warning: {problem}", file=sys.stderr)
    games = library.merge(library.load_index(), library.scan(cfg))
    for g in games:
        # A cache cleaner may have deleted an extracted cover: make it again.
        lost = (g.cover and Path(g.cover).parent == config.COVER_DIR
                and not Path(g.cover).is_file())
        if (not g.cover or lost) and Path(g.path).is_dir():
            try:
                g.cover = str(covers.extract(Path(g.path), g.engine, g.gid))
            except (OSError, ValueError) as exc:
                print(f"rpgrimoire: warning: no cover for '{g.name}': {exc}", file=sys.stderr)
    library.save_index(games)
    print(f"{len(games)} game(s) indexed, including previous entries; scanned {', '.join(cfg['library_paths'])}")
    return cmd_list(args, cfg, games)


def cmd_detect(args, cfg):
    det = detect.detect(Path(args.path))
    out = det.to_dict()
    out["movies"] = [p.name for p in detect.has_real_movies(
        Path(args.path), cfg["movies"]["min_bytes"])]
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if det.ok else 1


def runners_note(wanted, cfg):
    """Why a requested runner will not be used, or "" (see runners.override_problem)."""
    from . import runners
    if not wanted:
        return ""
    problem = runners.override_problem(wanted, launcher.available_runners(cfg))
    return f"{problem}; the automatic choice is used" if problem else ""


def cmd_run(args, cfg):
    games = library.load_index()
    last = getattr(args, "last", False)
    if last == bool(args.target):
        print("rpgrimoire: run: give a game (id, name or folder) or --last, not both or neither",
              file=sys.stderr)
        return 2
    target = None if last else Path(args.target).expanduser()

    if target is not None and target.is_dir():
        # make_gid() uses resolve(), so it identifies the same game even
        # when the received path contains ".." or a symlink.
        gid = library.make_gid(target)
        game = next((g for g in games if g.gid == gid), None)

        if game is None:
            det = detect.detect(target)
            if not det.ok:
                print("engine not detected in", target)
                return 1
            mv = detect.has_real_movies(
                target, cfg["movies"]["min_bytes"]
            )
            game = library.Game(
                gid=gid,
                path=str(target.resolve()),
                name=library.game_name(target.absolute()),
                engine=det.engine,
                confidence=det.confidence,
                evidence=det.evidence,
                notes=det.notes,
                entry=det.entry,
                has_movies=bool(mv),
                movie_count=len(mv),
            )
    else:
        if last:
            game = max((g for g in games if g.last_played),
                       key=lambda g: g.last_played, default=None)
            if game is None:
                print("rpgrimoire: no game has been played yet; start one with './rpgrimoire run <game>'",
                      file=sys.stderr)
                return 1
            print(f"last played: {game.gid}  {game.title}")
        else:
            game = _select_indexed_game(games, args.target)
        if game is None:
            return 1
        problem = _missing_folder(game)
        if problem:
            print(f"rpgrimoire: {problem}", file=sys.stderr)
            return 1

    # --runner is a temporary choice for this run only. Permanent
    # overrides are written explicitly by set-runner,
    # clear-runner or the GUI.
    from . import profiles
    cfg = profiles.apply(cfg, game.gid)
    if getattr(args, "cmd", "") in ("audio-check", "diagnose"):
        complete = True
        from . import diagnostics
        try:
            diagnostics.inspect_names(game)
            if args.cmd == "diagnose":
                complete = diagnostics.inspect(game, cfg, args.show)
        except (OSError, ValueError) as exc:
            print(exc, file=sys.stderr)
            return 1
        from . import audio, runners
        runner, why = runners.choose(game.engine, game.has_movies,
                                     args.runner or profiles.selected(cfg, game),
                                     launcher.available_runners(cfg))
        print(f"{game.engine}: {why}")
        try:
            audio.scan(game.path, game.engine, runner or "unknown", cfg, print)
        except (ValueError, OSError) as exc:
            print(exc, file=sys.stderr)
            return 1
        return 0 if complete else 2

    wanted = args.runner or profiles.selected(cfg, game)
    note = runners_note(wanted, cfg)
    if note:
        print(f"rpgrimoire: warning: {note}", file=sys.stderr)

    if getattr(args, "fix_asset_names", False):
        cfg = {**cfg, "easyrpg": {**cfg.get("easyrpg", {}), "fix_asset_names": True}}
    saved_override = game.runner_override
    game.runner_override = args.runner or profiles.selected(cfg, game)
    if args.runner:
        cfg = config._copy(cfg)
        cfg.setdefault('profiles', {}).setdefault(game.gid, {})['runner'] = args.runner

    if args.dry_run:
        plan = launcher.prepare(
            game, cfg, lambda m: print("  ", m), dry=True
        )
        if plan.argv:
            profiles.extras(plan, cfg, game.gid)
        print(json.dumps({
            "runner": plan.runner,
            "argv": plan.argv,
            "cwd": plan.cwd,
            "reason": plan.reason,
            "env": plan.env_diff(),
        }, indent=2))
        game.runner_override = saved_override
        return 0 if plan.argv else 1

    try:
        code = launcher.run(game, cfg, wait=True)
    finally:
        # Never turns --runner into a permanent preference.
        game.runner_override = saved_override

    # Updates the existing game or adds a new path to the index. The index is
    # read again here: another run may have finished while this game was open.
    library.record_run(game)
    return 0 if code == 0 else 1


def cmd_backup_saves(args, cfg):
    """Copy the saves of one game to the data folder. Originals are only read."""
    from . import cheats, profiles
    game = _select_indexed_game(library.load_index(), args.target)
    if game is None:
        return 1
    problem = _missing_folder(game)
    if problem:
        print(f"rpgrimoire: {problem}", file=sys.stderr)
        return 1
    config.ensure_dirs()
    prefix = f"save-backup-{game.gid}-{time.strftime('%Y%m%d-%H%M%S')}-"
    try:
        copied = cheats.backup(game.path, config.DATA_DIR, prefix=prefix)
    except ValueError as exc:
        print(f"rpgrimoire: backup-saves: nothing was copied: {exc}", file=sys.stderr)
        return 1
    if profiles.apply(cfg, game.gid).get("mkxp", {}).get("appdata"):
        print("note: mkxp.appdata is on for this game; saves written under "
              f"{config.DATA_DIR / 'appdata' / library.make_gid(game.path)} are NOT included")
    if copied is None:
        print(f"no standard RPG Maker save files found in {game.path}")
        return 1
    count = sum(p.is_file() for p in Path(copied).rglob("*"))
    print(f"{count} save file(s) of '{game.title}' copied to {copied}")
    print("  to restore one, copy it back into the game folder by hand (same subfolder)")
    return 0


_STAMP = r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d "
_RUN_START = re.compile(_STAMP + r"\[(\w+)\] .*: engine=\w+ movies=\d+ -> runner=")
_RUN_END = re.compile(_STAMP + r"\[\w+\] (?:exited with code|not launched|launch error|execution failed)")
_CONTROL = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|[\x00-\x08\x0b-\x1f\x7f-\x9f]")


def _last_run(lines, gid):
    """The log lines of the most recent launch of the game `gid`, or []."""
    def starts(line, wanted):
        m = _RUN_START.match(line)
        return bool(m) and (m[1] == gid) is wanted
    marker = next((i for i in range(len(lines) - 1, -1, -1) if starts(lines[i], True)), None)
    if marker is None:
        return []
    first = marker
    # Preparation messages (audio, versions) are written before the marker.
    while first and marker - first < 200 and not (
            _RUN_END.match(lines[first - 1]) or _RUN_START.match(lines[first - 1])):
        first -= 1
    end = marker + 1
    while end < len(lines) and not starts(lines[end], False):
        end += 1
        if _RUN_END.match(lines[end - 1]) and f"[{gid}]" in lines[end - 1]:
            break
    return lines[first:end]


def cmd_log(args, cfg):
    game = _select_indexed_game(library.load_index(), args.target)
    if game is None:
        return 1
    lines = []
    for path in (config.LOG_FILE.with_name(config.LOG_FILE.name + ".1"), config.LOG_FILE):
        try:
            lines += path.read_text(encoding="utf-8", errors="replace").split("\n")
        except FileNotFoundError:
            pass
    run = _last_run([line for line in lines if line], game.gid)
    if not run:
        print(f"no launch of '{game.title}' is in the log ({config.LOG_FILE})")
        return 1
    if args.lines > 0 and len(run) > args.lines:
        print(f"... {len(run) - args.lines} earlier line(s) left out (--lines 0 shows all)")
        run = run[-args.lines:]
    for line in run:
        # Game output is printed to the terminal: no control sequences.
        print(_CONTROL.sub("", line))
    return 0


DOCTOR_RTP_SUBDIRS = {
    "rm2k": "2000",
    "rm2k3": "2003",
    "xp": "xp",
    "vx": "vx",
    "vxace": "vxace",
}


def _doctor_runner_fix(kind, cfg):
    """Return an actionable fix for a missing runner."""
    fixes = {
        "easyrpg": (
            "install from the AUR: paru -S easyrpg-player (or yay)"
        ),
        "mkxpz": (
            "run './rpgrimoire doctor --net' to download mkxp-z 2.4.0"
        ),
        "nwjs": (
            "run './rpgrimoire doctor --net' to download NW.js "
            f"{cfg.get('nwjs_version', '0.120.0')} for RPG Maker MZ"
        ),
        "nwjs_mv": (
            "run './rpgrimoire doctor --net' to download dedicated NW.js "
            f"{cfg.get('nwjs_mv_version', '0.29.4')} for RPG Maker MV"
        ),
        "wine": (
            "install with: sudo pacman -S wine"
        ),
        "ffmpeg": (
            "install with: sudo pacman -S ffmpeg"
        ),
        "ffprobe": (
            "install with: sudo pacman -S ffmpeg"
        ),
    }
    return fixes.get(kind, "configure an executable in runner_paths")


def _doctor_audio_lines(cfg, rep):
    """Sound prerequisites that are not runners: SoundFont and converters."""
    from . import runners
    lines = []
    try:
        sf = runners.soundfont(cfg)
        lines.append("  soundfont " + (sf or "none selected (MIDI uses the player's own bank, if any)"))
        problem = runners.soundfont_problem(cfg)
        if problem:
            lines.append(f"    warning: {problem}")
        for tool in ("ffmpeg", "ffprobe"):
            if not rep.get(tool):
                lines.append(f"  {tool} missing: WMA, ADPCM WAV and tracker files are left as they are "
                             "(sudo pacman -S ffmpeg)")
    except Exception as exc:  # diagnostics must never fail the doctor
        lines.append(f"  check failed: {exc}")
    return lines


def _doctor_gui_lines():
    """Return GUI toolkit status lines without opening a window."""
    try:
        import PySide6
    except (ImportError, OSError) as pyside_error:
        try:
            import tkinter  # noqa: F401
        except (ImportError, OSError) as tkinter_error:
            return [
                "GUI:     unavailable",
                f"  PySide6 error: {pyside_error}",
                f"  Tkinter error: {tkinter_error}",
                "  fix: install one GUI toolkit with "
                "'sudo pacman -S pyside6' (preferred) or "
                "'sudo pacman -S tk'",
            ]
        return [
            "GUI:     Tkinter ok (PySide6 unavailable)",
            "  optional: install the preferred Qt GUI with "
            "'sudo pacman -S pyside6'",
        ]

    version = getattr(PySide6, "__version__", "unknown")
    return [f"GUI:     PySide6 {version} ok"]


def _doctor_download_missing(rep, cfg):
    """Download only missing runners managed by RPGrimoire."""
    downloads = (
        ("mkxpz", "mkxp-z 2.4.0", provision.fetch_mkxpz),
        (
            "nwjs",
            f"NW.js {cfg.get('nwjs_version', '0.120.0')} for MZ",
            provision.fetch_nwjs,
        ),
        (
            "nwjs_mv",
            "dedicated NW.js "
            f"{cfg.get('nwjs_mv_version', '0.29.4')} for MV",
            provision.fetch_nwjs_mv,
        ),
    )

    missing = [
        (kind, label, fetch)
        for kind, label, fetch in downloads
        if not rep.get(kind) or provision.version_note(kind, rep.get(kind), cfg)
    ]

    print("Downloads:")
    if not missing:
        print("  no managed runner downloads are needed")
        return

    for kind, label, fetch in missing:
        print(f"  downloading {label}...")
        result = fetch(cfg)
        if result:
            print(f"    installed: {result}")
        else:
            print(f"    failed: could not install {kind}")


def _doctor_download_video(cfg):
    """Optional video-capable Player: only when the user configured a build
    (https URL + SHA-256 + accepted). Nothing is downloaded otherwise."""
    managed = cfg.get("video", {}).get("managed", {})
    if not managed.get("url") or video.managed_player(cfg)[0]:
        return
    print("  downloading the configured video-capable EasyRPG Player (SHA-256 verified)...")
    result = video.fetch_managed(cfg, print)
    print(f"    installed: {result}" if result else "    failed: see messages above")


def cmd_doctor(args, cfg):
    rep = provision.report(cfg)

    from . import easy_backend
    print("EasyRPG:", easy_backend.describe(rep.get('easyrpg'), cfg))
    if not rep.get('easyrpg'):
        print("  Flatpak: flatpak install flathub org.easyrpg.player (backend auto or flatpak)")
    print("Runners:")
    for kind, runner_path in rep.items():
        print(f"  {kind:<8} {runner_path or 'missing'}")
        if not runner_path:
            print(f"    fix: {_doctor_runner_fix(kind, cfg)}")
        else:
            note = provision.version_note(kind, runner_path, cfg)
            if note:
                print(f"    warning: {note}")

    print("RTP:")
    for kind, rtp_path in provision.rtp_dirs().items():
        print(f"  {kind:<8} {rtp_path or 'missing'}")
        if not rtp_path:
            subdir = DOCTOR_RTP_SUBDIRS.get(kind, kind)
            print(
                "    fix: place a legally obtained RTP in "
                f"{config.RTP_DIR / subdir}"
            )

    print("Audio:")
    for line in _doctor_audio_lines(cfg, rep):
        print(line)

    try:
        for line in video.doctor_lines(cfg, rep.get("easyrpg")):
            print(line)
    except Exception as exc:  # diagnostics must never fail the doctor
        print(f"Cutscenes: check failed: {exc}")

    for line in _doctor_gui_lines():
        print(line)

    print(f"Python:  {sys.version.split()[0]}")
    print(f"Config:  {config.CONFIG_FILE}")
    print(f"Log:     {config.LOG_FILE}")
    for problem in config.PROBLEMS:
        print(f"  problem: {problem}")

    if args.net:
        _doctor_download_missing(rep, cfg)
        _doctor_download_video(cfg)

    return 0


def _require_folder(path, what):
    if not Path(path).is_dir():
        print(f"rpgrimoire: {what}: '{path}' is not a folder (check the path)", file=sys.stderr)
        return False
    return True


def cmd_casefix(args, cfg):
    root = Path(args.path)
    if not _require_folder(root, "casefix"):
        return 2
    n = casefix.undo(root) if args.undo else casefix.apply(root, print)
    print(f"{n} link(s) {'removed' if args.undo else 'created'}")
    return 0


def cmd_movies(args, cfg):
    root = Path(args.path)
    if args.restore:
        print("In-place restore disabled; original files left untouched.", file=sys.stderr)
        return 2
    else:
        if not _require_folder(root, "movies"):
            return 2
        out = movies.normalize(root, cfg, print)
        st = video.status(cfg, provision.report(cfg).get("easyrpg"))
        out["cutscenes"] = {
            "native_video": st["player"].native_video,
            "bridge": bool(st["bridge_enabled"] and st["external"]
                           and not st["player"].native_video),
            "external_player": st["external"].path if st["external"] else None}
        print(json.dumps(out, indent=2))
    return 0


def cmd_video(args, cfg):
    exe = provision.report(cfg).get("easyrpg")
    if args.action == "status":
        for line in video.doctor_lines(cfg, exe):
            print(line)
        return 0
    if args.action == "clear-cache":
        gone = video.clear_cache(runner=args.runner)
        print("removed: " + (", ".join(gone) if gone else "nothing to remove"))
        return 0
    # play: try the bridge player on one file, without opening a game
    if not args.path or not Path(args.path).is_file():
        print("video play needs an existing video file", file=sys.stderr)
        return 2
    player = video.find_external_player(cfg)
    if player is None:
        print("no external player: sudo pacman -S mpv", file=sys.stderr)
        return 1
    result = video.play_file(player, Path(args.path).resolve(), cfg)
    print(f"{player.kind}: {'ok' if result.played else 'failed'} "
          f"{result.reason} ({result.seconds:.1f}s)")
    return 0 if result.played else 1


def cmd_gui(args, cfg):
    try:
        from . import gui_qt
    except ImportError as exc:
        print(f"PySide6 unavailable ({exc}), falling back to Tkinter", file=sys.stderr)
        from . import gui_tk
        return gui_tk.main(cfg)
    return gui_qt.main(cfg)


def _encode_errors(exc):
    """Error handler for printing: bytes that Python surfaced as lone
    surrogates (Shift-JIS names) go out unchanged, like `surrogateescape`;
    any other character the terminal cannot show (a non-UTF-8 locale) becomes
    a backslash escape instead of raising UnicodeEncodeError."""
    if not isinstance(exc, UnicodeEncodeError):
        raise exc
    out = bytearray()
    for ch in exc.object[exc.start:exc.end]:
        code = ord(ch)
        if 0xDC80 <= code <= 0xDCFF:
            out.append(code - 0xDC00)
        else:
            out += (f"\\x{code:02x}" if code < 0x100 else
                    f"\\u{code:04x}" if code < 0x10000 else f"\\U{code:08x}").encode("ascii")
    return bytes(out), exc.end


codecs.register_error("rpgrimoire", _encode_errors)


def _widen_stdio():
    """Let game names whose bytes are not valid UTF-8, and characters the
    terminal's encoding lacks, print instead of raising UnicodeEncodeError.
    StringIO and other test streams are left alone."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="rpgrimoire")
        except (AttributeError, OSError, ValueError):
            pass


def _show_warning(message, category, filename, lineno, file=None, line=None):
    """Show config and library warnings as one plain line, not as a Python
    `UserWarning` pointing at a source file."""
    if issubclass(category, UserWarning) and filename.endswith(("config.py", "library.py")):
        text = f"rpgrimoire: warning: {message}\n"
    else:
        text = warnings.formatwarning(message, category, filename, lineno, line)
    try:
        (file or sys.stderr).write(text)
    except (OSError, ValueError):
        pass


def _release_stdout():
    """stdout was closed by the reader (`rpgrimoire list | head`): point it at
    /dev/null so the interpreter's final flush does not fail again."""
    try:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
    except (OSError, ValueError, AttributeError):
        pass


def _log_traceback():
    """Append the traceback of an unexpected error to the log. Returns True
    when it could be written."""
    import traceback
    try:
        config.STATE_DIR.mkdir(parents=True, exist_ok=True)
        with config.LOG_FILE.open("a", encoding="utf-8", errors="replace") as fh:
            fh.write(traceback.format_exc())
        return True
    except OSError:
        return False


def main(argv=None):
    """Run a command. Never ends with a raw traceback: Ctrl+C, a closed pipe,
    a file the user cannot access and unexpected errors each get one message
    and an exit code (130, 141, 1, 1). RPGRIMOIRE_DEBUG=1 restores tracebacks."""
    _widen_stdio()
    previous = warnings.showwarning
    warnings.showwarning = _show_warning
    try:
        code = _main(argv)
        sys.stdout.flush()
        return code
    except KeyboardInterrupt:
        print("\nrpgrimoire: interrupted", file=sys.stderr)
        return 130
    except BrokenPipeError:
        _release_stdout()
        return 141
    except Exception as exc:
        if os.environ.get("RPGRIMOIRE_DEBUG"):
            raise
        if isinstance(exc, OSError):
            where = (f" ({exc.filename})"
                     if exc.filename and str(exc.filename) not in str(exc) else "")
            print(f"rpgrimoire: error: {exc}{where}", file=sys.stderr)
        else:
            print(f"rpgrimoire: unexpected error: {type(exc).__name__}: {exc}", file=sys.stderr)
            logged = _log_traceback()
            print("  This looks like a bug. " + (f"Details were added to {config.LOG_FILE}."
                  if logged else "Run with RPGRIMOIRE_DEBUG=1 for details."), file=sys.stderr)
        return 1
    finally:
        warnings.showwarning = previous


def _main(argv=None):
    cfg = config.load()
    p = argparse.ArgumentParser(prog="rpgrimoire",
                                description="RPG Maker launcher for Linux")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("scan", help="scan folders and update the library")
    s = sub.add_parser("list", help="list games")
    s.add_argument("--json", action="store_true")
    s = sub.add_parser("detect", help="detect the engine of ONE folder")
    s.add_argument("path")
    s = sub.add_parser("run", help="run a game (id, name, or folder)")
    s.add_argument("target", nargs="?")
    s.add_argument("--last", action="store_true", help="run the most recently played game")
    s.add_argument("--runner", choices=RUNNER_CHOICES)
    s.add_argument("--fix-asset-names", action="store_true",
                   help="add temporary CP437/CP932 aliases on supervised EasyRPG runs")
    s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("diagnose", help="inspect game, scripts and audio without launching")
    s.add_argument("target")
    s.add_argument("--runner", choices=RUNNER_CHOICES)
    s.add_argument("--show", nargs="+", default=[])
    s = sub.add_parser("audio-check", help="inspect loose audio without launching or converting")
    s.add_argument("target", help="game id, name or directory")
    s.add_argument("--runner", choices=RUNNER_CHOICES)
    s = sub.add_parser("set-runner",
                       help="save a permanent runner override for a game")
    s.add_argument("target", help="game id, id prefix, or name")
    s.add_argument("runner", choices=RUNNER_CHOICES)
    s = sub.add_parser("clear-runner",
                       help="remove the saved runner override of a game")
    s.add_argument("target", help="game id, id prefix, or name")
    s = sub.add_parser("backup-saves", help="copy the save files of a game to the data folder")
    s.add_argument("target", help="game id, id prefix, or name")
    s = sub.add_parser("log", help="show the log of the last launch of a game")
    s.add_argument("target", help="game id, id prefix, or name")
    s.add_argument("--lines", type=int, default=200, help="show at most N lines (0: all)")
    s = sub.add_parser("doctor", help="check runners and dependencies")
    s.add_argument("--net", action="store_true")
    s = sub.add_parser("casefix", help="create lowercase symlinks (MV/MZ)")
    s.add_argument("path")
    s.add_argument("--undo", action="store_true")
    s = sub.add_parser("movies", help="test video conversion without installing the result")
    s.add_argument("path")
    s.add_argument("--restore", action="store_true")
    s = sub.add_parser("video", help="cutscene bridge: status, test playback, cache")
    s.add_argument("action", choices=("status", "play", "clear-cache"))
    s.add_argument("path", nargs="?")
    s.add_argument("--runner", action="store_true",
                   help="clear-cache: also remove the managed video Player")
    sub.add_parser("gui", help="open the graphical interface")
    args = p.parse_args(argv)
    handlers = {"scan": cmd_scan, "list": cmd_list, "detect": cmd_detect,
                "run": cmd_run, "audio-check": cmd_run, "diagnose": cmd_run, "set-runner": cmd_set_runner,
                "clear-runner": cmd_clear_runner, "doctor": cmd_doctor,
                "backup-saves": cmd_backup_saves, "log": cmd_log,
                "casefix": cmd_casefix, "movies": cmd_movies, "video": cmd_video,
                "gui": cmd_gui, None: cmd_gui}
    return handlers[args.cmd](args, cfg)
