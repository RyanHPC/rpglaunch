"""Linha de comando: rpgl --help"""
import argparse
import json
import sys
from pathlib import Path

from . import (__version__, casefix, config, covers, detect, launcher,
               library, movies, provision)


def cmd_list(args, cfg, games=None):
    games = games if games is not None else library.load_index()
    if getattr(args, "json", False):
        print(json.dumps([g.to_dict() for g in games], indent=2,
                         ensure_ascii=False))
        return 0
    if not games:
        print("biblioteca vazia; rode './rpgl scan'")
        return 0
    w = max(len(g.name) for g in games)
    for g in games:
        mv = f"  video x{g.movie_count}" if g.has_movies else ""
        conf = "" if g.confidence == "high" else f" [{g.confidence}]"
        print(f"{g.gid}  {g.name:<{w}}  {g.label}{conf}{mv}")
    return 0


def cmd_scan(args, cfg):
    games = library.merge(library.load_index(), library.scan(cfg))
    for g in games:
        if not g.cover:
            g.cover = str(covers.extract(Path(g.path), g.engine, g.gid))
    library.save_index(games)
    print(f"{len(games)} game(s) in {', '.join(cfg['library_paths'])}")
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
        game = library.find(games, args.target)
        if game is None:
            print("game not found:", args.target)
            return 1

    # --runner is a temporary choice for this run only. Permanent
    # permanentes sao gravadas explicitamente pela biblioteca/GUI.
    saved_override = game.runner_override
    if args.runner:
        game.runner_override = args.runner

    if args.dry_run:
        plan = launcher.prepare(
            game, cfg, lambda m: print("  ", m), dry=True
        )
        print(json.dumps({
            "runner": plan.runner,
            "argv": plan.argv,
            "cwd": plan.cwd,
            "reason": plan.reason,
            "env": plan.env_diff(),
        }, indent=2))
        game.runner_override = saved_override
        return 0

    try:
        code = launcher.run(game, cfg, wait=True)
    finally:
        # Never turns --runner into a permanent preference.
        game.runner_override = saved_override

    # Updates the existing game or adds a new path to the index.
    updated = []
    replaced = False
    for indexed in games:
        if indexed.gid == game.gid:
            updated.append(game)
            replaced = True
        else:
            updated.append(indexed)
    if not replaced:
        updated.append(game)

    library.save_index(updated)
    return 0 if code == 0 else 1


def cmd_doctor(args, cfg):
    rep = provision.report(cfg)
    print("Runners:")
    for kind, path in rep.items():
        print(f"  {kind:<8} {path or 'AUSENTE'}")
    print("RTP:")
    for k, p in provision.rtp_dirs().items():
        print(f"  {k:<8} {p or 'missing'}")
    try:
        import PySide6
        print(f"GUI:     PySide6 {PySide6.__version__} ok")
    except ImportError as exc:
        print(f"GUI:     PySide6 indisponivel ({exc}); usa Tkinter")
    print(f"Python:  {sys.version.split()[0]}")
    print(f"Config:  {config.CONFIG_FILE}")
    print(f"Log:     {config.LOG_FILE}")
    if args.net:
        print("Downloading mkxp-z (Kawariki URLs, not verified)...")
        print("  ", provision.fetch_mkxpz(cfg) or "failed; use the AppImage")
        if not rep.get("nwjs"):
            print("Baixando NW.js...")
            print("  ", provision.fetch_nwjs(cfg) or "failed")
        if not rep.get("nwjs_mv"):
            print("  downloading NW.js 0.29.4 for MV...")
            print("  ", provision.fetch_nwjs_mv(cfg) or "failed")
    return 0


def cmd_casefix(args, cfg):
    root = Path(args.path)
    n = casefix.undo(root) if args.undo else casefix.apply(root, print)
    print(f"{n} link(s) {'removido(s)' if args.undo else 'criado(s)'}")
    return 0


def cmd_movies(args, cfg):
    root = Path(args.path)
    if args.restore:
        print(f"{movies.restore(root)} video(s) restaurado(s)")
    else:
        print(json.dumps(movies.normalize(root, cfg, print), indent=2))
    return 0


def cmd_gui(args, cfg):
    try:
        from . import gui_qt
    except ImportError as exc:
        print(f"PySide6 indisponivel ({exc}), abrindo Tkinter", file=sys.stderr)
        from . import gui_tk
        return gui_tk.main(cfg)
    return gui_qt.main(cfg)


def main(argv=None):
    cfg = config.load()
    p = argparse.ArgumentParser(prog="rpgl",
                                description="Launcher de RPG Maker (Linux)")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("scan", help="scan folders and update the library")
    s = sub.add_parser("list", help="list games")
    s.add_argument("--json", action="store_true")
    s = sub.add_parser("detect", help="detect the engine of ONE folder")
    s.add_argument("path")
    s = sub.add_parser("run", help="run a game (id, name, or folder)")
    s.add_argument("target")
    s.add_argument("--runner", choices=["easyrpg", "mkxpz", "nwjs",
                                        "nwjs_mv", "wine"])
    s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("doctor", help="check runners and dependencies")
    s.add_argument("--net", action="store_true")
    s = sub.add_parser("casefix", help="create lowercase symlinks (MV/MZ)")
    s.add_argument("path")
    s.add_argument("--undo", action="store_true")
    s = sub.add_parser("movies", help="normalize RM2k/2k3 videos")
    s.add_argument("path")
    s.add_argument("--restore", action="store_true")
    sub.add_parser("gui", help="open the graphical interface")
    args = p.parse_args(argv)
    handlers = {"scan": cmd_scan, "list": cmd_list, "detect": cmd_detect,
                "run": cmd_run, "doctor": cmd_doctor,
                "casefix": cmd_casefix, "movies": cmd_movies,
                "gui": cmd_gui, None: cmd_gui}
    return handlers[args.cmd](args, cfg)
