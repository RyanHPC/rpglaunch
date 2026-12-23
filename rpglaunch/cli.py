"""Command line interface: rpgl --help"""
import argparse
import json
import sys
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
    return None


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


def cmd_list(args, cfg, games=None):
    games = games if games is not None else library.load_index()
    if getattr(args, "json", False):
        print(json.dumps([g.to_dict() for g in games], indent=2,
                         ensure_ascii=False))
        return 0
    if not games:
        print("library is empty; run './rpgl scan'")
        return 0
    w = max(len(g.name) for g in games)
    for g in games:
        mv = f"  video x{g.movie_count}" if g.has_movies else ""
        conf = "" if g.confidence == "high" else f" [{g.confidence}]"
        override = (f"  override={g.runner_override}"
                    if g.runner_override else "")
        print(f"{g.gid}  {g.name:<{w}}  "
              f"{g.label}{conf}{override}{mv}")
    return 0


def cmd_scan(args, cfg):
    games = library.merge(library.load_index(), library.scan(cfg))
    for g in games:
        if not g.cover and Path(g.path).is_dir():
            g.cover = str(covers.extract(Path(g.path), g.engine, g.gid))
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


def cmd_run(args, cfg):
    games = library.load_index()
    target = Path(args.target).expanduser()

    if target.is_dir():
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
                name=library.pretty_name(target),
                engine=det.engine,
                confidence=det.confidence,
                evidence=det.evidence,
                notes=det.notes,
                entry=det.entry,
                has_movies=bool(mv),
                movie_count=len(mv),
            )
    else:
        game = _select_indexed_game(games, args.target)
        if game is None:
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
            "install with: sudo pacman -S easyrpg-player"
        ),
        "mkxpz": (
            "run './rpgl doctor --net' to download mkxp-z 2.4.0"
        ),
        "nwjs": (
            "run './rpgl doctor --net' to download NW.js "
            f"{cfg.get('nwjs_version', '0.120.0')} for RPG Maker MZ"
        ),
        "nwjs_mv": (
            "run './rpgl doctor --net' to download dedicated NW.js "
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
    """Download only missing runners managed by RPGLaunch."""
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
        if not rep.get(kind)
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

    if args.net:
        _doctor_download_missing(rep, cfg)
        _doctor_download_video(cfg)

    return 0


def cmd_casefix(args, cfg):
    root = Path(args.path)
    n = casefix.undo(root) if args.undo else casefix.apply(root, print)
    print(f"{n} link(s) {'removed' if args.undo else 'created'}")
    return 0


def cmd_movies(args, cfg):
    root = Path(args.path)
    if args.restore:
        print("In-place restore disabled; original files left untouched.", file=sys.stderr)
        return 2
    else:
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


def _widen_stdio():
    """Let game names whose bytes are not valid UTF-8 print instead of
    raising UnicodeEncodeError on a strict UTF-8 locale. StringIO and other
    test streams are left alone."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="surrogateescape")
        except (AttributeError, OSError, ValueError):
            pass


def main(argv=None):
    _widen_stdio()
    cfg = config.load()
    p = argparse.ArgumentParser(prog="rpgl",
                                description="RPG Maker launcher for Linux")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("scan", help="scan folders and update the library")
    s = sub.add_parser("list", help="list games")
    s.add_argument("--json", action="store_true")
    s = sub.add_parser("detect", help="detect the engine of ONE folder")
    s.add_argument("path")
    s = sub.add_parser("run", help="run a game (id, name, or folder)")
    s.add_argument("target")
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
                "casefix": cmd_casefix, "movies": cmd_movies, "video": cmd_video,
                "gui": cmd_gui, None: cmd_gui}
    return handlers[args.cmd](args, cfg)
