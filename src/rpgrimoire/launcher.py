"""Coordinate preparation, launch and logging."""
import subprocess
import fcntl
import os
import sys
import tempfile
import shutil
import time
from pathlib import Path

from . import easy_backend
from . import audio, casefix, config, detect, provision, runners, video


LOG_LIMIT = 5 * 1024 * 1024


def _rotate_log(path, limit=LOG_LIMIT):
    """Keep one previous generation (`rpgrimoire.log.1`) so the log cannot
    grow for ever. A failure to rotate is not fatal: the log just keeps growing."""
    try:
        if path.stat().st_size > limit:
            os.replace(path, path.with_name(path.name + ".1"))
    except OSError:
        pass


def _logger():
    try:
        config.ensure_dirs()
        _rotate_log(config.LOG_FILE)
        fh = config.LOG_FILE.open("a", encoding="utf-8", errors="replace")
    except OSError as exc:
        # The game must still start: its output goes nowhere instead of
        # aborting with a traceback, and the user is told once.
        print(f"rpgrimoire: warning: cannot write the log {config.LOG_FILE}: "
              f"{getattr(exc, 'strerror', None) or exc}; this run is not logged",
              file=sys.stderr)
        fh = open(os.devnull, "a", encoding="utf-8")

    def log(msg):
        try:
            fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
            fh.flush()
        except OSError:
            pass  # disk full: the launch goes on, only the log line is lost
    return log, fh


def available_runners(cfg):
    rep = provision.report(cfg)
    return {runners.EASYRPG: rep.get("easyrpg"),
            runners.MKXPZ: rep.get("mkxpz"),
            runners.NWJS: rep.get("nwjs"),
            runners.NWJS_MV: rep.get("nwjs_mv"),
            runners.WINE: rep.get("wine")
            if cfg.get("wine", {}).get("enabled", True) else None}


def prepare(game, cfg, log, dry=False, avail=None):
    root = Path(game.path)
    if avail is None:
        avail = available_runners(cfg)
    if (game.engine in detect.LCF_ENGINES and not avail.get(runners.EASYRPG)
            and easy_backend.mode(cfg) != 'auto'
            and game.runner_override in ('', None, runners.EASYRPG)):
        why = easy_backend.describe(None, cfg)
        log(why)
        return runners.Plan(runners.EASYRPG, [], {}, str(root), why)
    runner, why = runners.choose(game.engine, game.has_movies,
                                 game.runner_override, avail)
    log(f"[{game.gid}] {game.name}: engine={game.engine} "
        f"movies={game.movie_count} -> runner={runner or 'NONE'} ({why})")
    game.runner = runner
    if not runner:
        return runners.Plan("", [], {}, str(root), why)
    if runner in (runners.NWJS, runners.NWJS_MV):
        issue = detect.package_issue(detect.package_path(root))
        if issue:
            return runners.Plan(runner, [], {}, str(root), issue)
    if not dry:
        if (runner == runners.WINE and game.engine in detect.LCF_ENGINES
                and game.has_movies):
            log("Wine: keeping original videos; legacy codecs may not play")
        if runner in (runners.NWJS, runners.NWJS_MV) and \
                cfg.get("casefix", {}).get("nwjs", True):
            try:
                n = casefix.apply(root, log)
            except OSError as exc:
                log(f"casefix skipped: {exc}")
                n = 0
            if n:
                log(f"[{game.gid}] casefix: {n} symlinks")
    return runners.build(root, game.engine, runner, cfg, avail, dry,
                         gid=game.gid)


def _without_unwritable_mkxp(avail, log):
    """mkxp-z reads one mkxp.json that sits beside its binary, so it can only
    be used from a folder RPGrimoire may write to. A root-owned install (for
    example /usr/bin) used to fail at launch with "Permission denied" instead
    of falling back to the next runner."""
    exe = avail.get(runners.MKXPZ)
    if exe and not os.access(Path(exe).parent, os.W_OK | os.X_OK):
        log(f"mkxp-z at {exe} cannot be used: {Path(exe).parent} is not writable "
            "(mkxp.json must be written beside the binary). Copy mkxp-z to a folder "
            "you own and set runner_paths.mkxpz")
        return {**avail, runners.MKXPZ: None}
    return avail


def _discard_overlay(path, log):
    """Remove the temporary NW.js package made for the speed tool. Only
    symbolic links and two generated files live there; rmtree removes the
    links themselves and never follows them into the game."""
    path = Path(path)
    if path.name.startswith('rpgrimoire-speed-') and path.parent == config.CACHE_DIR.resolve():
        shutil.rmtree(path, ignore_errors=True)
        if path.exists():
            log(f'cheats: could not remove temporary package {path}')


def run(game, cfg, wait=True):
    from . import profiles
    cfg = profiles.apply(cfg, game.gid)
    previous = game.runner_override
    game.runner_override = profiles.selected(cfg, game)
    try:
        return _supervised(game, cfg, wait)
    finally:
        game.runner_override = previous


def _supervised(game, cfg, wait):
    from . import profiles
    log, fh = _logger()
    session = guard = backup = target = nw_overlay = None
    proc = bridge = None
    try:
        # mkxp-z reads a single configuration beside its binary.
        avail = available_runners(cfg)
        avail = video.with_managed(avail, game, cfg, log)
        avail = _without_unwritable_mkxp(avail, log)
        selected, _ = runners.choose(game.engine, game.has_movies,
                                     game.runner_override, avail)
        if selected in (runners.NWJS, runners.NWJS_MV):
            note = provision.version_note(selected, avail.get(selected), cfg)
            if note:
                log(f"[{game.gid}] {note}")
        if selected == runners.MKXPZ:
            if not wait:
                log("mkxp-z needs a supervised process")
                return -1
            guard = (config.STATE_DIR / "mkxp.lock").open("a")
            try:
                fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                log("mkxp-z busy: close the other game first")
                return -1
            target = Path(avail[selected]).parent / "mkxp.json"
            if target.is_symlink():
                raise OSError("Use a dedicated mkxp-z directory without a linked mkxp.json")
            if target.exists():
                with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as temp:
                    saved = Path(temp.name)
                try:
                    shutil.copy2(target, saved)
                except OSError:
                    saved.unlink(missing_ok=True)
                    raise
                backup = saved
        if selected in (runners.MKXPZ, runners.EASYRPG) and wait:
            try:
                audio.sweep(config.CACHE_DIR)
                session = tempfile.TemporaryDirectory(dir=config.CACHE_DIR, prefix="session-")
                (Path(session.name) / audio.OWNER).write_text(str(os.getpid()))
                overlay = audio.scan(game.path, game.engine, selected, cfg, log, Path(session.name))
                cfg = {**cfg, **overlay}
            except (OSError, ValueError) as exc:
                log(f"audio: using originals: {exc}")
        if selected == runners.MKXPZ:
            mk = cfg.get("mkxp", {})
            log(f"mkxp: preload={runners.compat(game.engine, mk)}; options={mk!r}")
        plan = prepare(game, cfg, log, avail=avail)
        if not plan.argv:
            log(f"[{game.gid}] not launched: {plan.reason}")
            return -1
        from . import cheats
        spec = cheats.contract(cfg)
        if spec and plan.runner != runners.WINE and cfg['cheats'].get('backup_saves'):
            copied = cheats.backup(game.path, config.DATA_DIR)
            log(f'[rpgrimoire-speed] {game.gid} backup={copied or "no standard saves found"}')
        if spec and plan.runner in (runners.NWJS, runners.NWJS_MV):
            try:
                nw_overlay = cheats.nw_overlay(plan.argv[-1], config.CACHE_DIR, spec)
                plan.argv[-1] = str(nw_overlay)
                log(f'[rpgrimoire-speed] {game.gid} {spec} cache={nw_overlay}')
            except (OSError, ValueError, KeyError, TypeError) as exc:
                log(f'[rpgrimoire-speed] disabled: {exc}')
        elif spec:
            log(f'[rpgrimoire-speed] {game.gid} runner={plan.runner} test-play={"--test-play" in plan.argv}')
        profiles.extras(plan, cfg, game.gid)
        log(f"[{game.gid}] exec cwd={plan.cwd} argv={plan.argv}")
        if plan.runner == runners.EASYRPG:
            log(plan.reason)
        warn = (wait and plan.runner == runners.EASYRPG
                and not isinstance(avail.get(runners.EASYRPG), easy_backend.Flatpak)
                and cfg.get('easyrpg', {}).get('warn_formats', True))
        if (wait and plan.runner == runners.EASYRPG and game.has_movies
                and game.engine in detect.LCF_ENGINES):
            try:
                bridge = video.setup(game, cfg, avail.get(runners.EASYRPG), log)
            except Exception as exc:  # fall back to the previous behaviour
                log(f'[{game.gid}] movies: bridge unavailable: {exc}')
        watch = warn or bridge is not None
        offset = os.fstat(fh.fileno()).st_size if plan.runner == runners.MKXPZ else None
        try:
            proc = subprocess.Popen(plan.argv, cwd=plan.cwd, env=plan.env,
                                    stdout=subprocess.PIPE if watch else fh,
                                    stderr=subprocess.STDOUT)
        except OSError as exc:
            log(f"[{game.gid}] execution failed: {exc}")
            game.last_exit_code = -1
            return -1
        game.last_played = time.time()
        game.play_count += 1
        if not wait:
            return 0
        if bridge is not None:
            bridge.attach(proc)
        if watch:
            try:
                easy_backend.monitor(proc, fh, game.gid, log, warn=warn,
                                     hook=bridge.on_line if bridge else None)
            except Exception as exc:
                log(f'monitor: {exc}')
                if proc.stdout:
                    # Closing the pipe would kill the game with SIGPIPE on its
                    # next write; keep reading and discard instead.
                    easy_backend.drain(proc.stdout)
                    proc.stdout.close()
        if bridge is not None:
            bridge.close()
        code = proc.wait()
        game.last_exit_code = code
        if bridge is not None and bridge.stats['requested']:
            log(f'[{game.gid}] {bridge.summary()}')
        if offset is not None:
            from .mkxp_errors import diagnose
            diagnose(offset, game.gid, log)
        log(f"[{game.gid}] exited with code {code}")
        return code
    except (OSError, ValueError) as exc:
        log(f"[{game.gid}] launch error: {exc}")
        game.last_exit_code = -1
        return -1
    finally:
        if bridge is not None:
            bridge.close()  # never leave a frozen game behind
        # Never release a shared mkxp.json while a supervised process is alive.
        if guard is not None and proc is not None and proc.poll() is None:
            proc.wait()
        if backup is not None:
            try:
                os.replace(backup, target)
            except OSError as exc:
                log(f"Restore mkxp.json manually from {backup}: {exc}")
        if guard is not None:
            # Keep the lock until restoration has completed, including error paths.
            guard.close()
        if nw_overlay is not None and (proc is None or proc.poll() is not None):
            _discard_overlay(nw_overlay, log)
        if session:
            try:
                session.cleanup()
            except OSError as exc:
                log(f"audio: failed to clean up session: {exc}")
        fh.close()
